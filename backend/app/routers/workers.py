"""Register workers and read their saved profiles."""

from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth_utils import create_token
from app.database import get_db
from app.models import Platform, User, UserRole, Worker
from app.schemas import AuthResponse, WorkerCreate, WorkerOnboardingRequest, WorkerResponse
from app.security import get_current_user, require_admin, require_self_or_admin

router = APIRouter(prefix="/workers", tags=["Workers"])
DatabaseSession = Annotated[Session, Depends(get_db)]


@router.post("/onboarding", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def complete_onboarding(
    payload: WorkerOnboardingRequest,
    db: DatabaseSession,
    current_user: User | None = Depends(get_current_user),
):
    """Complete 4-step onboarding wizard and link worker profile to user."""
    # Compute average daily income
    avg_income = (payload.min_daily_income + payload.max_daily_income) / Decimal("2.0")
    avg_income = avg_income.quantize(Decimal("0.01"))

    # Determine primary platform enum
    all_platforms = list(payload.platforms)
    if payload.custom_platform:
        all_platforms.append(payload.custom_platform)
    platforms_str = ", ".join(all_platforms) if all_platforms else "Swiggy"

    primary_platform = Platform.SWIGGY
    for p in all_platforms:
        p_clean = p.strip().capitalize()
        if p_clean in Platform._value2member_map_:
            primary_platform = Platform(p_clean)
            break

    # Aadhaar last 4
    last4 = payload.aadhaar_number[-4:] if payload.aadhaar_number and len(payload.aadhaar_number) >= 4 else None

    worker = Worker(
        full_name=payload.full_name,
        city=payload.city,
        platform=primary_platform,
        average_daily_income=avg_income,
        experience_days=30,
        phone_number=payload.contact_number,
        marital_status=payload.marital_status,
        email=payload.email,
        aadhaar_last4=last4,
        aadhaar_verified=payload.aadhaar_verified,
        selfie_verified=payload.selfie_verified,
        selfie_data_url=payload.selfie_data_url,
        platform_id_url=payload.platform_id_url,
        min_daily_income=payload.min_daily_income,
        max_daily_income=payload.max_daily_income,
        working_hours=payload.working_hours,
        employment_type=payload.employment_type,
        vehicle_type=payload.vehicle_type,
        platforms_list=platforms_str,
        nominee_name=payload.nominee_name,
        nominee_relationship=payload.nominee_relationship,
        nominee_contact=payload.nominee_contact,
        nominee_dob=payload.nominee_dob,
        payout_upi_id=payload.payout_upi_id,
    )
    db.add(worker)
    db.flush()

    # Link to user if authenticated
    user = current_user
    if user:
        user.worker_id = worker.id
    else:
        # Create user with email / phone if unauthenticated
        username = payload.email or f"worker_{worker.id.hex[:6]}"
        user = User(
            username=username,
            password_hash="onboarded_worker",
            worker_id=worker.id,
        )
        db.add(user)

    db.commit()
    db.refresh(worker)
    db.refresh(user)

    return AuthResponse(user=user, worker=worker, token=create_token(user.id))



@router.post("", response_model=WorkerResponse, status_code=status.HTTP_201_CREATED)
def register_worker(payload: WorkerCreate, db: DatabaseSession):
    worker = Worker(**payload.model_dump())
    db.add(worker)
    db.commit()
    db.refresh(worker)
    return worker


@router.get("", response_model=list[WorkerResponse], dependencies=[Depends(require_admin)])
def list_workers(
    db: DatabaseSession,
    current_user: User | None = Depends(get_current_user),
):
    # Authenticated workers can never list other workers, even if AUTH_ENFORCED=false.
    if current_user is not None and current_user.role != UserRole.ADMIN:
        if not current_user.worker_id:
            return []
        own = db.get(Worker, current_user.worker_id)
        return [own] if own else []
    return db.scalars(select(Worker).order_by(Worker.created_at, Worker.id)).all()


@router.get("/{worker_id}", response_model=WorkerResponse, dependencies=[Depends(require_self_or_admin)])
def get_worker(
    worker_id: UUID,
    db: DatabaseSession,
    current_user: User | None = Depends(get_current_user),
):
    # Authenticated workers can only view their own profile, even if AUTH_ENFORCED=false.
    if (
        current_user is not None
        and current_user.role != UserRole.ADMIN
        and current_user.worker_id != worker_id
    ):
        raise HTTPException(status_code=403, detail="You can only access your own profile.")
    worker = db.get(Worker, worker_id)
    if worker is None:
        raise HTTPException(status_code=404, detail="Worker not found")
    return worker
