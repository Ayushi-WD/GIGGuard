"""Weekly income check-in endpoints."""

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CheckinResult, ProfileStatus, User, WeeklyCheckin, Worker
from app.pricing_schemas import PriceBreakdownOut, QuoteResponse
from app.security import ensure_self_or_admin, get_current_user, require_self_or_admin
from app.services.checkins import default_last_week_bounds, evaluate_and_save_checkin
from app.services.identity import save_private_data_url
from app.services.policy_pricing import quote_policy

router = APIRouter(prefix="/checkins", tags=["Check-ins"])
DatabaseSession = Annotated[Session, Depends(get_db)]


class CheckinCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    worker_id: UUID
    week_start: date | None = None
    days_worked: int = Field(ge=0, le=7)
    lowest_day_earnings: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    highest_day_earnings: Decimal = Field(ge=0, le=5000, max_digits=12, decimal_places=2)
    total_earned: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    average_hours_per_day: float = Field(default=6.0, ge=1.0, le=16.0)
    earnings_screenshot_ref: str | None = None
    earnings_screenshot_data_url: str | None = None

    @model_validator(mode="after")
    def validate_earnings_range(self):
        if self.lowest_day_earnings > self.highest_day_earnings:
            raise ValueError("Lowest day's earnings cannot be higher than highest day's earnings.")
        return self


class CheckinOut(BaseModel):
    id: UUID
    worker_id: UUID
    week_start: date
    week_end: date
    days_worked: int
    lowest_day_earnings: Decimal
    highest_day_earnings: Decimal
    total_earned: Decimal
    average_hours_per_day: float
    earnings_screenshot_ref: str | None
    checks_passed: list[str]
    notes: list[str]
    result: CheckinResult
    checked_income_used: Decimal
    review_status: str
    review_note: str | None = None
    created_at: datetime


class VerificationStepOut(BaseModel):
    step: int
    label: str
    passed: bool


class CheckinSubmitResponse(BaseModel):
    checkin: CheckinOut
    checks: list[VerificationStepOut]
    result: CheckinResult
    notes: list[str]
    price: QuoteResponse
    released_claims: int = 0


def _to_checkin_out(row: WeeklyCheckin) -> CheckinOut:
    try:
        checks = json.loads(row.checks_passed or "[]")
    except json.JSONDecodeError:
        checks = []
    try:
        notes = json.loads(row.notes or "[]")
    except json.JSONDecodeError:
        notes = []
    ts = row.created_at.replace(tzinfo=timezone.utc) if row.created_at.tzinfo is None else row.created_at
    return CheckinOut(
        id=row.id,
        worker_id=row.worker_id,
        week_start=row.week_start,
        week_end=row.week_end,
        days_worked=row.days_worked,
        lowest_day_earnings=row.lowest_day_earnings,
        highest_day_earnings=row.highest_day_earnings,
        total_earned=row.total_earned,
        average_hours_per_day=row.average_hours_per_day,
        earnings_screenshot_ref=row.earnings_screenshot_ref,
        checks_passed=checks,
        notes=notes,
        result=row.result,
        checked_income_used=row.checked_income_used,
        review_status=row.review_status,
        review_note=row.review_note,
        created_at=ts,
    )


class ScreenshotUploadPayload(BaseModel):
    data_url: str = Field(min_length=10)


@router.post("/screenshot")
def upload_earnings_screenshot(
    payload: ScreenshotUploadPayload,
    user: User | None = Depends(get_current_user),
):
    owner = str(user.id) if user else "anon"
    try:
        ref, _ = save_private_data_url("earnings", owner, payload.data_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"uploaded": True, "earnings_screenshot_ref": ref}


@router.post("", response_model=CheckinSubmitResponse, status_code=201)
def submit_checkin(
    payload: CheckinCreateRequest,
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    ensure_self_or_admin(user, payload.worker_id)
    worker = db.get(Worker, payload.worker_id)
    if worker is None:
        raise HTTPException(status_code=404, detail="Worker not found")

    screenshot_ref = payload.earnings_screenshot_ref
    if payload.earnings_screenshot_data_url and not screenshot_ref:
        try:
            screenshot_ref, _ = save_private_data_url(
                "earnings", str(worker.id), payload.earnings_screenshot_data_url
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    checkin, released = evaluate_and_save_checkin(
        db,
        worker=worker,
        week_start=payload.week_start,
        days_worked=payload.days_worked,
        lowest_day_earnings=payload.lowest_day_earnings,
        highest_day_earnings=payload.highest_day_earnings,
        total_earned=payload.total_earned,
        average_hours_per_day=payload.average_hours_per_day,
        earnings_screenshot_ref=screenshot_ref,
    )
    db.commit()
    db.refresh(checkin)

    quote = quote_policy(db, worker)
    breakdown_out = None
    if quote.breakdown is not None:
        breakdown_out = PriceBreakdownOut(
            risk_part=quote.breakdown.risk_part,
            earnings_part=quote.breakdown.earnings_part,
            hours_part=quote.breakdown.hours_part,
            steady_week_discount=quote.breakdown.steady_week_discount,
            total=quote.breakdown.total_premium,
            checked_income=quote.breakdown.checked_income,
            hours_per_day=quote.breakdown.hours_per_day,
            clean_weeks_streak=quote.breakdown.clean_weeks_streak,
        )

    out = _to_checkin_out(checkin)
    steps = [
        VerificationStepOut(
            step=1,
            label="Reading your week…",
            passed=checkin.result == CheckinResult.LOOKS_GOOD,
        ),
        VerificationStepOut(
            step=2,
            label="Checking your details…",
            passed=worker.verification_status == ProfileStatus.ACTIVE,
        ),
        VerificationStepOut(
            step=3,
            label="Working out your fair price…",
            passed=True,
        ),
    ]
    return CheckinSubmitResponse(
        checkin=out,
        checks=steps,
        result=out.result,
        notes=out.notes,
        price=QuoteResponse(
            worker_id=worker.id,
            risk_score=quote.risk_score,
            weekly_premium=quote.premium,
            pricing_method=quote.method,
            breakdown=breakdown_out,
        ),
        released_claims=released,
    )


@router.get(
    "/worker/{worker_id}",
    response_model=list[CheckinOut],
    dependencies=[Depends(require_self_or_admin)],
)
def worker_checkins(worker_id: UUID, db: DatabaseSession):
    rows = db.scalars(
        select(WeeklyCheckin)
        .where(WeeklyCheckin.worker_id == worker_id)
        .order_by(WeeklyCheckin.week_start.desc(), WeeklyCheckin.created_at.desc())
    ).all()
    return [_to_checkin_out(row) for row in rows]


@router.get("/default-week")
def get_default_week():
    start, end = default_last_week_bounds()
    return {"week_start": start.isoformat(), "week_end": end.isoformat()}
