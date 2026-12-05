"""Policy activation, disruption simulation, claim, policy and payout endpoints."""

from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.claims_schemas import (
    AdminAnalyticsOut,
    ClaimOut,
    ClaimReviewItem,
    PayoutOut,
    PolicyCreate,
    PolicyCreatedOut,
    PolicyOut,
    SimulateRequest,
    SimulateResponse,
)
from app.database import get_db
from app.models import Claim, ClaimStatus, DisruptionEvent, Payout, Policy, PolicyStatus, ProfileStatus, User, Worker
from app.security import ensure_self_or_admin, get_current_user, require_admin, require_self_or_admin
from app.services.checkins import has_recent_checkin
from app.services.claims import settle_claim, trigger_event
from app.services.policy_pricing import quote_policy

router = APIRouter(tags=["claims"])


@router.post("/policies", response_model=PolicyCreatedOut, status_code=201)
def activate_policy(
    body: PolicyCreate,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    """Activate one week of cover. The premium is calculated by the server,
    any premium or risk_score in the request is ignored."""
    ensure_self_or_admin(user, body.worker_id)

    worker = db.get(Worker, body.worker_id)
    if worker is None:
        raise HTTPException(status_code=404, detail="Worker not found")

    if worker.verification_status != ProfileStatus.ACTIVE:
        raise HTTPException(
            status_code=403,
            detail="Your profile is not active yet. We'll let you know as soon as it's checked.",
        )

    start = body.week_start or date.today()
    end = start + timedelta(days=6)

    if worker.is_v2_profile and not has_recent_checkin(db, worker.id, start):
        raise HTTPException(
            status_code=400,
            detail="Please complete your weekly income check-in before starting cover.",
        )

    overlap = db.scalar(
        select(Policy).where(
            Policy.worker_id == body.worker_id,
            Policy.status == PolicyStatus.ACTIVE,
            Policy.week_start <= end,
            Policy.week_end >= start,
        )
    )
    if overlap:
        raise HTTPException(
            status_code=409, detail="Worker already has an active policy for this week"
        )

    quote = quote_policy(db, worker, today=start)
    policy = Policy(
        worker_id=body.worker_id,
        week_start=start,
        week_end=end,
        premium=quote.premium,
        risk_score=float(quote.risk_score),
        risk_part=quote.breakdown.risk_part if (quote.breakdown and quote.checkin_id) else None,
        earnings_part=quote.breakdown.earnings_part if (quote.breakdown and quote.checkin_id) else None,
        hours_part=quote.breakdown.hours_part if (quote.breakdown and quote.checkin_id) else None,
        discount_part=quote.breakdown.steady_week_discount if (quote.breakdown and quote.checkin_id) else None,
        checkin_id=quote.checkin_id,
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return PolicyCreatedOut(
        **PolicyOut.model_validate(policy).model_dump(),
        pricing_method=quote.method,
    )


@router.get(
    "/policies/worker/{worker_id}",
    response_model=list[PolicyOut],
    dependencies=[Depends(require_self_or_admin)],
)
def worker_policies(worker_id: UUID, db: Session = Depends(get_db)):
    """All policies for a worker, newest first. The frontend picks the active one."""
    return db.scalars(
        select(Policy)
        .where(Policy.worker_id == worker_id)
        .order_by(Policy.week_start.desc(), Policy.created_at.desc())
    ).all()


@router.post(
    "/simulate/disruption",
    response_model=SimulateResponse,
    dependencies=[Depends(require_admin)],
)
def simulate_disruption(
    body: SimulateRequest,
    auto_approve: bool = False,
    db: Session = Depends(get_db),
):
    """Admin-only demo endpoint (when AUTH_ENFORCED is on)."""
    event, claims = trigger_event(
        db,
        city=body.city,
        disruption_type=body.disruption_type,
        value=body.value,
        duration_hours=body.duration_hours,
        source="simulated",
        auto_approve=auto_approve,
    )
    db.commit()

    if event is None:
        return SimulateResponse(
            triggered=False,
            severity_pct=0,
            event_id=None,
            claims_created=0,
            total_payout=Decimal("0.00"),
        )
    return SimulateResponse(
        triggered=True,
        severity_pct=event.severity_pct,
        event_id=event.id,
        claims_created=len(claims),
        total_payout=sum((c.payout_amount for c in claims), Decimal("0.00")),
    )


@router.get(
    "/claims/worker/{worker_id}",
    response_model=list[ClaimOut],
    dependencies=[Depends(require_self_or_admin)],
)
def worker_claims(worker_id: UUID, db: Session = Depends(get_db)):
    return db.scalars(
        select(Claim)
        .where(Claim.worker_id == worker_id)
        .order_by(Claim.created_at.desc())
    ).all()


@router.get(
    "/payouts/worker/{worker_id}",
    response_model=list[PayoutOut],
    dependencies=[Depends(require_self_or_admin)],
)
def worker_payouts(worker_id: UUID, db: Session = Depends(get_db)):
    """Money actually paid to a worker, newest first."""
    return db.scalars(
        select(Payout)
        .where(Payout.worker_id == worker_id)
        .order_by(Payout.paid_at.desc())
    ).all()


@router.get(
    "/claims/review-queue",
    response_model=list[ClaimReviewItem],
    dependencies=[Depends(require_admin)],
)
def claims_review_queue(db: Session = Depends(get_db)):
    """Claims flagged by the fraud engine for manual review (score 30-60)."""
    rows = db.execute(
        select(Claim, Worker, DisruptionEvent)
        .join(Worker, Worker.id == Claim.worker_id)
        .join(DisruptionEvent, DisruptionEvent.id == Claim.event_id)
        .where(Claim.status == ClaimStatus.REVIEW)
        .order_by(Claim.created_at.desc())
    ).all()

    items = []
    for claim, worker, event in rows:
        items.append(ClaimReviewItem(
            id=claim.id,
            worker_id=worker.id,
            worker_name=worker.full_name,
            city=worker.city,
            disruption_type=event.disruption_type,
            payout_amount=claim.payout_amount,
            status=claim.status,
            fraud_score=claim.fraud_score,
            created_at=claim.created_at,
        ))
    return items


@router.post(
    "/claims/{claim_id}/approve",
    response_model=ClaimOut,
    dependencies=[Depends(require_admin)],
)
def approve_claim(claim_id: UUID, db: Session = Depends(get_db)):
    """Admin overrides review status to APPROVED and releases payout."""
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    settle_claim(db, claim)
    db.commit()
    db.refresh(claim)
    return claim


@router.post(
    "/claims/{claim_id}/score",
    response_model=ClaimOut,
    dependencies=[Depends(require_admin)],
)
def score_claim_endpoint(claim_id: UUID, db: Session = Depends(get_db)):
    """Evaluate a pending claim against fraud layers and determine approved/review/rejected."""
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    event = db.get(DisruptionEvent, claim.event_id)
    from app.services.fraud import evaluate_and_score_claim
    score = evaluate_and_score_claim(db, claim, event)
    claim.fraud_score = score
    if score < 30.0:
        settle_claim(db, claim)
    elif score <= 60.0:
        claim.status = ClaimStatus.REVIEW
    else:
        claim.status = ClaimStatus.REJECTED
    db.commit()
    db.refresh(claim)
    return claim



@router.post(
    "/claims/{claim_id}/reject",
    response_model=ClaimOut,
    dependencies=[Depends(require_admin)],
)
def reject_claim(claim_id: UUID, db: Session = Depends(get_db)):
    """Admin rejects a claim under review."""
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    claim.status = ClaimStatus.REJECTED
    db.commit()
    db.refresh(claim)
    return claim


@router.get(
    "/admin/analytics",
    response_model=AdminAnalyticsOut,
    dependencies=[Depends(require_admin)],
)
def admin_analytics(db: Session = Depends(get_db)):
    """Loss ratio, fraud rate, claims and payouts per city and week."""
    from sqlalchemy import func
    total_workers = db.scalar(select(func.count(Worker.id))) or 0
    active_policies = db.scalar(select(func.count(Policy.id)).where(Policy.status == PolicyStatus.ACTIVE)) or 0
    total_claims = db.scalar(select(func.count(Claim.id))) or 0
    approved_claims = db.scalar(select(func.count(Claim.id)).where(Claim.status == ClaimStatus.APPROVED)) or 0
    review_claims = db.scalar(select(func.count(Claim.id)).where(Claim.status == ClaimStatus.REVIEW)) or 0
    rejected_claims = db.scalar(select(func.count(Claim.id)).where(Claim.status == ClaimStatus.REJECTED)) or 0

    total_premiums = db.scalar(select(func.sum(Policy.premium))) or Decimal("0.00")
    total_payouts = db.scalar(select(func.sum(Payout.amount))) or Decimal("0.00")

    loss_ratio = float(total_payouts / total_premiums) if total_premiums > Decimal("0.00") else 0.0
    fraud_rate = float(rejected_claims / total_claims) if total_claims > 0 else 0.0

    # City breakdown
    city_rows = db.execute(
        select(Worker.city, func.count(Worker.id), func.count(Claim.id))
        .outerjoin(Claim, Claim.worker_id == Worker.id)
        .group_by(Worker.city)
    ).all()
    city_breakdown = [
        {"city": row[0], "workers": row[1], "claims": row[2]} for row in city_rows
    ]

    return AdminAnalyticsOut(
        total_workers=total_workers,
        active_policies=active_policies,
        total_claims=total_claims,
        approved_claims=approved_claims,
        review_claims=review_claims,
        rejected_claims=rejected_claims,
        total_premiums_collected=total_premiums,
        total_payouts_disbursed=total_payouts,
        loss_ratio=round(loss_ratio, 4),
        fraud_rate=round(fraud_rate, 4),
        city_breakdown=city_breakdown,
    )


@router.post(
    "/admin/policies/expire",
    dependencies=[Depends(require_admin)],
)
def run_policy_expiry(db: Session = Depends(get_db)):
    """Expire all active policies past their week_end date."""
    from app.services.scheduler import expire_stale_policies
    expired_count = expire_stale_policies(db)
    return {"expired_policies": expired_count}


@router.post(
    "/admin/weather/poll",
    dependencies=[Depends(require_admin)],
)
def run_weather_poll(db: Session = Depends(get_db)):
    """Poll live weather/AQI for active policy cities and auto-create claims."""
    from app.services.scheduler import poll_weather_for_active_cities
    return poll_weather_for_active_cities(db)


@router.post(
    "/admin/disruptions/declare",
    response_model=SimulateResponse,
    dependencies=[Depends(require_admin)],
)
def declare_disruption(body: SimulateRequest, db: Session = Depends(get_db)):
    """Admin endpoint to officially declare a flood, curfew, or severe disruption."""
    event, claims = trigger_event(
        db,
        city=body.city,
        disruption_type=body.disruption_type,
        value=body.value,
        duration_hours=body.duration_hours,
        source="admin_declared",
        auto_approve=False,
    )
    db.commit()
    if event is None:
        return SimulateResponse(
            triggered=False,
            severity_pct=0,
            event_id=None,
            claims_created=0,
            total_payout=Decimal("0.00"),
        )
    return SimulateResponse(
        triggered=True,
        severity_pct=event.severity_pct,
        event_id=event.id,
        claims_created=len(claims),
        total_payout=sum((c.payout_amount for c in claims), Decimal("0.00")),
    )

