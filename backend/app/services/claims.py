"""Creates disruption events and auto-generated claims."""

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Claim,
    ClaimStatus,
    DisruptionEvent,
    DisruptionType,
    Payout,
    Policy,
    PolicyStatus,
    WeeklyCheckin,
    Worker,
)
from app.services.fraud import evaluate_and_score_claim
from app.services.trigger import calculate_payout, severity_pct


def _latest_income(db: Session, worker: Worker):
    latest = db.scalar(
        select(WeeklyCheckin)
        .where(WeeklyCheckin.worker_id == worker.id)
        .order_by(WeeklyCheckin.week_start.desc(), WeeklyCheckin.created_at.desc())
    )
    if latest is not None and latest.checked_income_used > 0:
        return latest.checked_income_used
    return worker.average_daily_income


def _has_recent_checkin(db: Session, worker_id, today: date) -> bool:
    cutoff = today - timedelta(days=14)
    row = db.scalar(
        select(WeeklyCheckin).where(
            WeeklyCheckin.worker_id == worker_id,
            WeeklyCheckin.week_end >= cutoff,
        )
    )
    return row is not None


def settle_claim(db: Session, claim: Claim) -> None:
    """Approve a claim and release the payout. Safe to call twice."""
    if db.scalar(select(Payout).where(Payout.claim_id == claim.id)):
        return
    claim.status = ClaimStatus.APPROVED
    db.add(Payout(claim_id=claim.id, worker_id=claim.worker_id, amount=claim.payout_amount))


def trigger_event(
    db: Session,
    *,
    city: str,
    disruption_type: DisruptionType,
    value: float,
    duration_hours: float,
    source: str,
    auto_approve: bool = False,
    now: datetime | None = None,
) -> tuple[DisruptionEvent | None, list[Claim]]:
    """Record a disruption and create a claim for every covered worker in the city.

    Returns (None, []) if the value does not cross any threshold.
    The caller is responsible for db.commit().
    """
    pct = severity_pct(disruption_type, value)
    if pct == 0:
        return None, []

    now = now or datetime.now(timezone.utc)
    today = now.date()
    city_key = city.strip().lower()

    # Weather multiplier: how many different disruption types hit this city today?
    earlier_types = db.scalars(
        select(DisruptionEvent.disruption_type).where(
            func.lower(DisruptionEvent.city) == city_key,
            DisruptionEvent.detected_at >= datetime.combine(today, time.min, tzinfo=timezone.utc),
        )
    ).all()
    concurrent = len(set(earlier_types) | {disruption_type})

    event = DisruptionEvent(
        city=city.strip(),
        disruption_type=disruption_type,
        measured_value=value,
        severity_pct=pct,
        duration_hours=duration_hours,
        source=source,
        detected_at=now,
    )
    db.add(event)
    db.flush()

    # Every worker in this city with an active policy covering today
    rows = db.execute(
        select(Worker, Policy)
        .join(Policy, Policy.worker_id == Worker.id)
        .where(
            func.lower(Worker.city) == city_key,
            Policy.status == PolicyStatus.ACTIVE,
            Policy.week_start <= today,
            Policy.week_end >= today,
        )
    ).all()

    claims: list[Claim] = []
    for worker, policy in rows:
        income = _latest_income(db, worker)
        missing_checkin = worker.is_v2_profile and not _has_recent_checkin(db, worker.id, today)
        claim_status = ClaimStatus.ON_HOLD if missing_checkin else ClaimStatus.PENDING
        claim = Claim(
            policy_id=policy.id,
            worker_id=worker.id,
            event_id=event.id,
            payout_amount=calculate_payout(
                income, pct, duration_hours, concurrent
            ),
            status=claim_status,
        )
        db.add(claim)
        claims.append(claim)
    db.flush()

    if auto_approve:
        for claim in claims:
            if claim.status == ClaimStatus.ON_HOLD:
                continue
            score = evaluate_and_score_claim(db, claim, event)
            claim.fraud_score = score
            settle_claim(db, claim)
    return event, claims