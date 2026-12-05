"""Weekly income check-in validation, consistency checks, capping, and held-claim release."""

import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CheckinResult,
    Claim,
    ClaimStatus,
    DisruptionEvent,
    WeeklyCheckin,
    Worker,
)
from app.services.claims import settle_claim
from app.services.fraud import evaluate_and_score_claim
from app.services.trigger import calculate_payout


def default_last_week_bounds(today: date | None = None) -> tuple[date, date]:
    """Return (last_monday, last_sunday) relative to today."""
    ref = today or date.today()
    this_monday = ref - timedelta(days=ref.weekday())
    last_monday = this_monday - timedelta(days=7)
    last_sunday = last_monday + timedelta(days=6)
    return last_monday, last_sunday


def clean_weeks_streak(db: Session, worker_id) -> int:
    """Count consecutive recent check-ins with result == LOOKS_GOOD."""
    rows = db.scalars(
        select(WeeklyCheckin)
        .where(WeeklyCheckin.worker_id == worker_id)
        .order_by(WeeklyCheckin.week_start.desc(), WeeklyCheckin.created_at.desc())
    ).all()
    streak = 0
    for row in rows:
        if row.result == CheckinResult.LOOKS_GOOD:
            streak += 1
        else:
            break
    return streak


def latest_checked_income(db: Session, worker: Worker) -> Decimal:
    """Return the latest checked daily income, or fall back to worker.average_daily_income."""
    latest = db.scalar(
        select(WeeklyCheckin)
        .where(WeeklyCheckin.worker_id == worker.id)
        .order_by(WeeklyCheckin.week_start.desc(), WeeklyCheckin.created_at.desc())
    )
    if latest is not None and latest.checked_income_used > 0:
        return latest.checked_income_used
    return worker.average_daily_income


def has_recent_checkin(db: Session, worker_id, reference_date: date | None = None) -> bool:
    """True if worker has a check-in covering the previous week (within 14 days)."""
    ref = reference_date or date.today()
    cutoff = ref - timedelta(days=14)
    row = db.scalar(
        select(WeeklyCheckin).where(
            WeeklyCheckin.worker_id == worker_id,
            WeeklyCheckin.week_end >= cutoff,
        )
    )
    return row is not None


def evaluate_and_save_checkin(
    db: Session,
    *,
    worker: Worker,
    week_start: date | None,
    days_worked: int,
    lowest_day_earnings: Decimal,
    highest_day_earnings: Decimal,
    total_earned: Decimal | None,
    average_hours_per_day: float,
    earnings_screenshot_ref: str | None = None,
    now: datetime | None = None,
) -> tuple[WeeklyCheckin, int]:
    """Validate check-in, run consistency checks, cap income, and release held claims.

    Returns (WeeklyCheckin, released_claims_count).
    """
    now = now or datetime.now(timezone.utc)
    if week_start is None:
        w_start, w_end = default_last_week_bounds(now.date())
    else:
        w_start = week_start
        w_end = week_start + timedelta(days=6)

    if days_worked == 0:
        total_val = Decimal("0.00")
        declared_avg = Decimal("0.00")
    else:
        if total_earned is not None:
            total_val = Decimal(total_earned).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            declared_avg = (total_val / Decimal(days_worked)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            midpoint = (lowest_day_earnings + highest_day_earnings) / Decimal("2")
            declared_avg = midpoint.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total_val = (declared_avg * Decimal(days_worked)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    prior = db.scalars(
        select(WeeklyCheckin)
        .where(WeeklyCheckin.worker_id == worker.id)
        .order_by(WeeklyCheckin.week_start.desc(), WeeklyCheckin.created_at.desc())
    ).all()

    notes: list[str] = []
    checks_passed: list[str] = []
    needs_human_look = False

    if days_worked > 0:
        # 1. Total earned between (lowest * days) and (highest * days)
        min_possible = lowest_day_earnings * Decimal(days_worked)
        max_possible = highest_day_earnings * Decimal(days_worked)
        if total_val < min_possible or total_val > max_possible:
            notes.append(
                "Your weekly total doesn't quite fit between your lowest and highest days. "
                "Could you double-check the numbers?"
            )
        else:
            checks_passed.append("total_within_daily_range")

        # 2. Earnings per hour between ₹30 and ₹400
        per_hour = declared_avg / Decimal(str(average_hours_per_day))
        if per_hour < Decimal("30") or per_hour > Decimal("400"):
            notes.append(
                "Your hourly earnings look a bit unusual for delivery work (₹30–₹400/hr). "
                "Could you check your hours or total?"
            )
        else:
            checks_passed.append("hourly_rate_reasonable")

        # 3 & 4. Compare against previous week & earlier average
        if prior:
            prev_income = prior[0].checked_income_used
            if prev_income > 0:
                pct_change = abs(declared_avg - prev_income) / prev_income
                if pct_change > Decimal("0.60"):
                    notes.append(
                        "This week looks quite different from last week (over 60% change). "
                        "Could you check the numbers once?"
                    )
                else:
                    checks_passed.append("consistent_with_last_week")

            positive_prior = [p.checked_income_used for p in prior if p.checked_income_used > 0]
            if positive_prior:
                earlier_avg = sum(positive_prior, Decimal("0")) / Decimal(len(positive_prior))
                if earlier_avg > 0 and declared_avg > earlier_avg * Decimal("2"):
                    notes.append(
                        "This week's daily average is more than double your earlier average."
                    )
                else:
                    checks_passed.append("consistent_with_history")
        else:
            # 5. First week: average above ₹1,000 gets a human look
            if declared_avg > Decimal("1000"):
                needs_human_look = True
                notes.append(
                    "Since this is your first week and your daily average is above ₹1,000, "
                    "a person on our team will take a quick look within 24 hours."
                )
            else:
                checks_passed.append("first_week_within_threshold")
    else:
        checks_passed.append("no_work_this_week")

    if needs_human_look:
        result = CheckinResult.NEEDS_QUICK_LOOK
        review_status = "pending"
    elif notes:
        result = CheckinResult.SMALL_NOTE
        review_status = "auto"
    else:
        result = CheckinResult.LOOKS_GOOD
        review_status = "auto"

    # Section 9: Cap income used for payouts and pricing
    if prior:
        last_4 = [p.checked_income_used for p in prior[:4] if p.checked_income_used > 0]
        if last_4:
            avg_4 = sum(last_4, Decimal("0")) / Decimal(len(last_4))
            cap = (avg_4 * Decimal("1.30")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            checked_income = min(declared_avg, cap)
        else:
            checked_income = min(declared_avg, Decimal("1500.00"))
    else:
        checked_income = min(declared_avg, Decimal("1500.00"))

    checked_income = checked_income.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    checkin = WeeklyCheckin(
        worker_id=worker.id,
        week_start=w_start,
        week_end=w_end,
        days_worked=days_worked,
        lowest_day_earnings=lowest_day_earnings.quantize(Decimal("0.01")),
        highest_day_earnings=highest_day_earnings.quantize(Decimal("0.01")),
        total_earned=total_val,
        average_hours_per_day=float(average_hours_per_day),
        earnings_screenshot_ref=earnings_screenshot_ref,
        checks_passed=json.dumps(checks_passed),
        notes=json.dumps(notes),
        result=result,
        checked_income_used=checked_income,
        review_status=review_status,
    )
    db.add(checkin)
    if checked_income > 0:
        worker.average_daily_income = checked_income
    worker.working_hours = float(average_hours_per_day)
    db.flush()

    # Release any ON_HOLD claims for this worker (within 3 days or pending check-in)
    held_claims = db.scalars(
        select(Claim).where(
            Claim.worker_id == worker.id,
            Claim.status == ClaimStatus.ON_HOLD,
        )
    ).all()

    released_count = 0
    for claim in held_claims:
        event = db.get(DisruptionEvent, claim.event_id)
        if event is not None and checked_income > 0:
            claim.payout_amount = calculate_payout(
                checked_income, event.severity_pct, event.duration_hours, 1
            )
            score = evaluate_and_score_claim(db, claim, event)
            claim.fraud_score = score
            if score < 30:
                settle_claim(db, claim)
            elif score <= 60:
                claim.status = ClaimStatus.REVIEW
            else:
                claim.status = ClaimStatus.REJECTED
        else:
            settle_claim(db, claim)
        released_count += 1

    return checkin, released_count
