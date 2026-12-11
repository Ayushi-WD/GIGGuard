"""FastAPI entry point for backend."""

import logging
import os
import sys
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select

from app.auth_utils import hash_password
from app.database import Base, ensure_schema_migrations, make_engine, make_session_factory
from app.models import Platform, Policy, PolicyStatus, ProfileStatus, User, UserRole, Worker
from app.routers.admin_verifications import router as admin_verifications_router
from app.routers.auth import router as auth_router
from app.routers.checkins import router as checkins_router
from app.routers.claims import router as claims_router
from app.routers.kyc import router as kyc_router
from app.routers.pricing import router as pricing_router
from app.routers.profile import router as profile_router
from app.routers.risk import router as risk_router
from app.routers.signals import router as signals_router
from app.routers.workers import router as workers_router

logger = logging.getLogger("gig_guard")


def seed_default_admin(session_factory):
    """Create the admin account if it does not exist.

    Requires ADMIN_PASSWORD environment variable. Does not set a fallback
    default — admin must be explicitly configured before deployment.
    """
    admin_password = os.getenv("ADMIN_PASSWORD")
    if not admin_password:
        logger.warning(
            "ADMIN_PASSWORD is not set: no default admin account will be created. "
            "Set ADMIN_PASSWORD before any real deployment."
        )
        return

    with session_factory() as session:
        admin_user = session.scalar(select(User).where(func.lower(User.username) == "admin"))
        if admin_user:
            return

        session.add(
            User(
                username="admin",
                password_hash=hash_password(admin_password),
                role=UserRole.ADMIN,
            )
        )
        session.commit()
        logger.info("Default admin account created.")


def seed_demo_customer(session_factory):
    """Create a pre-verified demo customer (worker) account for showcasing without registration."""
    demo_username = "demo@gigguard.in"
    demo_password = os.getenv("DEMO_CUSTOMER_PASSWORD")
    if not demo_password:
        return

    with session_factory() as session:
        existing = session.scalar(
            select(User).where(func.lower(User.username) == demo_username)
        )
        if existing:
            return

        worker = Worker(
            full_name="Ravi Sharma",
            city="Mumbai",
            platform=Platform.SWIGGY,
            average_daily_income=Decimal("750.00"),
            experience_days=365,
            phone_number="9876543210",
            email=demo_username,
            aadhaar_last4="9012",
            aadhaar_verified=True,
            aadhaar_result="verified",
            selfie_verified=True,
            working_hours=9.0,
            employment_type="full_time",
            vehicle_type="Two-wheeler",
            payout_upi_id="ravi.sharma@okaxis",
            date_of_birth="1997-04-12",
            months_on_platform=12,
            partner_id="SWG-40291",
            verification_status=ProfileStatus.ACTIVE,
            verification_date=datetime.now(timezone.utc),
            consent_accepted_at=datetime.now(timezone.utc),
            is_v2_profile=True,
        )
        session.add(worker)
        session.flush()

        user = User(
            username=demo_username,
            password_hash=hash_password(demo_password),
            role=UserRole.WORKER,
            worker_id=worker.id,
            full_name="Ravi Sharma",
            email=demo_username,
            profile_status=ProfileStatus.ACTIVE,
            activation_step=7,
        )
        session.add(user)

        today = date.today()
        session.add(
            Policy(
                worker_id=worker.id,
                week_start=today,
                week_end=today + timedelta(days=6),
                premium=Decimal("49.00"),
                risk_score=0.28,
                risk_part=Decimal("20.00"),
                earnings_part=Decimal("18.00"),
                hours_part=Decimal("15.00"),
                discount_part=Decimal("-4.00"),
                status=PolicyStatus.ACTIVE,
            )
        )
        session.commit()


@asynccontextmanager
async def lifespan(application: FastAPI):
    Base.metadata.create_all(application.state.engine)
    ensure_schema_migrations(application.state.engine)
    seed_default_admin(application.state.session_factory)
    if "pytest" not in sys.modules and os.getenv("DEMO_CUSTOMER_PASSWORD"):
        seed_demo_customer(application.state.session_factory)
    try:
        yield
    finally:
        application.state.engine.dispose()


app = FastAPI(title="GIG-Guard API", version="0.1.0", lifespan=lifespan)
app.state.engine = make_engine()
app.state.session_factory = make_session_factory(app.state.engine)

_raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000")
_cors_origins = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(workers_router)
app.include_router(pricing_router)
app.include_router(risk_router)
app.include_router(claims_router)
app.include_router(kyc_router)
app.include_router(signals_router)
app.include_router(profile_router)
app.include_router(checkins_router)
app.include_router(admin_verifications_router)


@app.get("/")
def root() -> dict[str, str]:
    """Return a welcome message for the API."""
    return {"message": "Welcome to GIG-Guard API"}


@app.get("/health")
def health() -> dict[str, str]:
    """Confirm the API can respond to requests."""
    return {"status": "ok"}