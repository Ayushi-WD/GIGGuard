"""Authentication router for login, registration, and session info."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth_utils import create_token, hash_password, verify_password
from app.database import get_db
from app.models import ProfileStatus, User, UserRole, Worker
from app.schemas import AuthResponse, RegisterRequest, UserLogin, UserPublic, UserSignUp
from app.security import require_admin, get_current_user

router = APIRouter(prefix="/auth", tags=["Auth"])
DatabaseSession = Annotated[Session, Depends(get_db)]


@router.post("/login", response_model=AuthResponse)
def login(payload: UserLogin, db: DatabaseSession):
    username = payload.username.strip()
    # Case-insensitive username lookup
    user = db.scalar(select(User).where(func.lower(User.username) == username.lower()))

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    worker = None
    if user.worker_id:
        worker = db.get(Worker, user.worker_id)

    return AuthResponse(user=user, worker=worker, token=create_token(user.id))


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DatabaseSession):
    """Minimal registration as advised by mentor: Email and password only."""
    email = payload.email.strip().lower()
    if payload.confirm_password and payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match",
        )

    existing = db.scalar(select(User).where(func.lower(User.username) == email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists. Please log in.",
        )

    user = User(
        username=email,
        password_hash=hash_password(payload.password),
        role=UserRole.WORKER,
        worker_id=None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return AuthResponse(user=user, worker=None, token=create_token(user.id))


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: UserSignUp, db: DatabaseSession):
    raw_username = payload.username or payload.email
    if not raw_username:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Email or username is required.",
        )
    username = raw_username.strip()
    email = payload.email.strip().lower() if payload.email else (username.lower() if "@" in username else None)

    # Stage 1 rule: password at least 8 characters when using email-based Stage 1 signup
    is_legacy_full = all(
        v is not None
        for v in (payload.city, payload.platform, payload.average_daily_income, payload.experience_days)
    )
    if not is_legacy_full and len(payload.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 8 characters.",
        )

    existing = db.scalar(select(User).where(func.lower(User.username) == username.lower()))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email or username already exists.",
        )

    worker = None
    profile_status = ProfileStatus.ACCOUNT_CREATED
    if is_legacy_full:
        worker = Worker(
            full_name=(payload.full_name or username).strip(),
            city=payload.city,
            platform=payload.platform,
            average_daily_income=payload.average_daily_income,
            experience_days=payload.experience_days,
            email=email,
            verification_status=ProfileStatus.ACTIVE,
        )
        db.add(worker)
        db.flush()
        profile_status = ProfileStatus.ACTIVE

    user = User(
        username=username.lower() if (not payload.username and email) else username,
        password_hash=hash_password(payload.password),
        role=UserRole.WORKER,
        worker_id=worker.id if worker else None,
        full_name=payload.full_name.strip() if payload.full_name else None,
        email=email,
        profile_status=profile_status,
        activation_step=1,
    )
    db.add(user)
    db.commit()
    if worker:
        db.refresh(worker)
    db.refresh(user)

    return AuthResponse(user=user, worker=worker, token=create_token(user.id))


@router.get("/users", response_model=list[UserPublic])
def list_users(db: DatabaseSession, _admin: User | None = Depends(require_admin)):
    return db.scalars(select(User).order_by(User.created_at)).all()


@router.get("/users/by-username/{username}", response_model=dict)
def get_user_email_by_username(username: str, db: DatabaseSession):
    """Look up email by username for login."""
    user = db.scalar(select(User).where(func.lower(User.username) == username.lower()))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"email": user.email}

@router.get("/me", response_model=UserPublic)
def current_user(user: User | None = Depends(get_current_user)):
    if user is None:
        raise HTTPException(status_code=401, detail="Missing or invalid token")
    return user
