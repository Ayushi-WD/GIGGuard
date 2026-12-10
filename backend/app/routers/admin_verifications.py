"""Admin verification queue for activation profiles and flagged weekly check-ins."""

import json
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditLog,
    CheckinResult,
    Nominee,
    ProfileStatus,
    User,
    UserRole,
    WeeklyCheckin,
    Worker,
)
from app.security import get_current_user, require_admin
from app.services.identity import download_private_file

router = APIRouter(tags=["Admin Verifications"])
DatabaseSession = Annotated[Session, Depends(get_db)]


class VerificationDecisionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    decision: Literal["approve", "ask_for_change", "reject"]
    reason: str | None = Field(default=None, max_length=500)


class NomineeOut(BaseModel):
    name: str
    relationship: str
    phone: str
    date_of_birth: str
    share_percentage: int


class VerificationQueueItem(BaseModel):
    worker_id: UUID
    full_name: str
    city: str
    platform: str
    partner_id: str | None
    months_on_platform: int | None
    phone_number: str | None
    email: str | None
    date_of_birth: str | None
    aadhaar_last4: str | None
    aadhaar_result: str | None
    selfie_ref: str | None
    platform_proof_ref: str | None
    verification_status: ProfileStatus
    created_at: datetime
    is_oldest: bool
    overdue_24h: bool
    nominees: list[NomineeOut]


class FlaggedCheckinItem(BaseModel):
    checkin_id: UUID
    worker_id: UUID
    worker_name: str
    city: str
    week_start: str
    week_end: str
    days_worked: int
    total_earned: str
    checked_income_used: str
    notes: list[str]
    review_status: str
    created_at: datetime


class VerificationQueueResponse(BaseModel):
    profiles: list[VerificationQueueItem]
    checkins: list[FlaggedCheckinItem]


@router.get(
    "/admin/verifications",
    response_model=VerificationQueueResponse,
    dependencies=[Depends(require_admin)],
)
def list_verifications(
    db: DatabaseSession,
    admin: User | None = Depends(get_current_user),
):
    now = datetime.now(timezone.utc)
    cutoff_24h = now - timedelta(hours=24)

    workers = db.scalars(
        select(Worker)
        .where(Worker.verification_status == ProfileStatus.UNDER_REVIEW)
        .order_by(Worker.created_at.asc())
    ).all()

    profiles: list[VerificationQueueItem] = []
    for idx, w in enumerate(workers):
        created = w.created_at.replace(tzinfo=timezone.utc) if w.created_at.tzinfo is None else w.created_at
        nominees = db.scalars(select(Nominee).where(Nominee.worker_id == w.id)).all()
        profiles.append(
            VerificationQueueItem(
                worker_id=w.id,
                full_name=w.full_name,
                city=w.city,
                platform=w.platform.value,
                partner_id=w.partner_id,
                months_on_platform=w.months_on_platform,
                phone_number=w.phone_number,
                email=w.email,
                date_of_birth=w.date_of_birth,
                aadhaar_last4=w.aadhaar_last4,
                aadhaar_result=w.aadhaar_result,
                selfie_ref=w.selfie_ref,
                platform_proof_ref=w.platform_proof_ref,
                verification_status=w.verification_status,
                created_at=created,
                is_oldest=(idx == 0),
                overdue_24h=(created < cutoff_24h),
                nominees=[
                    NomineeOut(
                        name=n.name,
                        relationship=n.relationship,
                        phone=n.phone,
                        date_of_birth=n.date_of_birth,
                        share_percentage=n.share_percentage,
                    )
                    for n in nominees
                ],
            )
        )

    flagged_rows = db.execute(
        select(WeeklyCheckin, Worker)
        .join(Worker, Worker.id == WeeklyCheckin.worker_id)
        .where(
            WeeklyCheckin.result == CheckinResult.NEEDS_QUICK_LOOK,
            WeeklyCheckin.review_status == "pending",
        )
        .order_by(WeeklyCheckin.created_at.asc())
    ).all()

    checkins: list[FlaggedCheckinItem] = []
    for c, w in flagged_rows:
        created = c.created_at.replace(tzinfo=timezone.utc) if c.created_at.tzinfo is None else c.created_at
        try:
            notes = json.loads(c.notes or "[]")
        except json.JSONDecodeError:
            notes = []
        checkins.append(
            FlaggedCheckinItem(
                checkin_id=c.id,
                worker_id=w.id,
                worker_name=w.full_name,
                city=w.city,
                week_start=c.week_start.isoformat(),
                week_end=c.week_end.isoformat(),
                days_worked=c.days_worked,
                total_earned=str(c.total_earned),
                checked_income_used=str(c.checked_income_used),
                notes=notes,
                review_status=c.review_status,
                created_at=created,
            )
        )

    db.add(
        AuditLog(
            actor_user_id=admin.id if admin else None,
            action="admin_viewed_queue",
            target_type="queue",
            target_id="verifications",
        )
    )
    db.commit()

    return VerificationQueueResponse(profiles=profiles, checkins=checkins)


@router.post(
    "/admin/verifications/{worker_id}/decision",
    dependencies=[Depends(require_admin)],
)
def decide_verification(
    worker_id: UUID,
    payload: VerificationDecisionRequest,
    db: DatabaseSession,
    admin: User | None = Depends(get_current_user),
):
    worker = db.get(Worker, worker_id)
    if worker is None:
        raise HTTPException(status_code=404, detail="Worker not found")

    if payload.decision in ("ask_for_change", "reject") and not (payload.reason and payload.reason.strip()):
        raise HTTPException(
            status_code=422,
            detail="Please write a short reason in plain words so the worker knows what to do.",
        )

    now = datetime.now(timezone.utc)
    if payload.decision == "approve":
        new_status = ProfileStatus.ACTIVE
        reason = None
    elif payload.decision == "ask_for_change":
        new_status = ProfileStatus.NEEDS_ATTENTION
        reason = payload.reason.strip()
    else:
        new_status = ProfileStatus.REJECTED
        reason = payload.reason.strip()

    worker.verification_status = new_status
    worker.verification_date = now
    worker.verification_note = reason

    linked_user = db.scalar(select(User).where(User.worker_id == worker.id))
    if linked_user:
        linked_user.profile_status = new_status
        linked_user.status_reason = reason

    db.add(
        AuditLog(
            actor_user_id=admin.id if admin else None,
            action=f"verification_{payload.decision}",
            target_type="worker",
            target_id=str(worker.id),
            reason=reason,
        )
    )
    db.commit()
    return {
        "worker_id": str(worker.id),
        "verification_status": new_status.value,
        "reason": reason,
        "decided_at": now.isoformat(),
    }


@router.post(
    "/admin/checkins/{checkin_id}/decision",
    dependencies=[Depends(require_admin)],
)
def decide_checkin(
    checkin_id: UUID,
    payload: VerificationDecisionRequest,
    db: DatabaseSession,
    admin: User | None = Depends(get_current_user),
):
    checkin = db.get(WeeklyCheckin, checkin_id)
    if checkin is None:
        raise HTTPException(status_code=404, detail="Check-in not found")

    now = datetime.now(timezone.utc)
    status_map = {
        "approve": "approved",
        "ask_for_change": "needs_change",
        "reject": "rejected",
    }
    checkin.review_status = status_map[payload.decision]
    checkin.reviewed_by = admin.id if admin else None
    checkin.reviewed_at = now
    checkin.review_note = payload.reason.strip() if payload.reason else None

    db.add(
        AuditLog(
            actor_user_id=admin.id if admin else None,
            action=f"checkin_{payload.decision}",
            target_type="weekly_checkin",
            target_id=str(checkin.id),
            reason=checkin.review_note,
        )
    )
    db.commit()
    return {
        "checkin_id": str(checkin.id),
        "review_status": checkin.review_status,
        "reason": checkin.review_note,
        "decided_at": now.isoformat(),
    }


@router.get("/admin/files/{category}/{filename}")
def get_private_file(
    category: str,
    filename: str,
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    """Serve private selfie/proof/earnings file to an admin or the owning worker."""
    if category not in ("selfies", "proofs", "earnings"):
        raise HTTPException(status_code=404, detail="File not found")

    rel_ref = f"{category}/{filename}"
    if user is not None and user.role != UserRole.ADMIN:
        # Must own the worker or user prefix
        allowed = filename.startswith(str(user.id)) or (
            user.worker_id is not None and filename.startswith(str(user.worker_id))
        )
        if not allowed:
            raise HTTPException(status_code=403, detail="Access denied")

    file_data = download_private_file(rel_ref)
    if file_data is None:
        raise HTTPException(status_code=404, detail="File not found")

    if user and user.role == UserRole.ADMIN:
        db.add(
            AuditLog(
                actor_user_id=user.id,
                action="admin_viewed_file",
                target_type=category,
                target_id=rel_ref,
            )
        )
        db.commit()

    raw_bytes, media_type = file_data
    return Response(content=raw_bytes, media_type=media_type)
