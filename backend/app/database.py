"""Database configuration and one SQLAlchemy session per request."""

import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

from fastapi import Request
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker


BACKEND_DIR = Path(__file__).resolve().parents[1]

# Load backend/.env for the running app.
# Never under pytest, so tests always stay on SQLite
# and cannot reach the hosted database.
if "pytest" not in sys.modules and load_dotenv is not None:
    load_dotenv(BACKEND_DIR / ".env", override=False)


class Base(DeclarativeBase):
    pass


DEFAULT_DATABASE_URL = "sqlite:///" + (
    BACKEND_DIR / "gig_guard.db"
).as_posix()


def make_engine(database_url: str | None = None):
    url = make_url(
        database_url
        or os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    )

    # Accept the connection string as Supabase provides it.
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg")

    if url.get_backend_name() == "sqlite":
        return create_engine(
            url,
            connect_args={"check_same_thread": False}
        )

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=5,
    )


def make_session_factory(engine):
    return sessionmaker(
        bind=engine,
        expire_on_commit=False
    )


def get_db(request: Request):
    with request.app.state.session_factory() as session:
        yield session


def ensure_schema_migrations(engine) -> None:
    """Add new V2 columns to existing SQLite/PostgreSQL tables if missing."""


    migrations: dict[str, list[tuple[str, str]]] = {
        "users": [
            ("full_name", "VARCHAR(150)"),
            ("email", "VARCHAR(150)"),
            (
                "profile_status",
                "VARCHAR(30) NOT NULL DEFAULT 'account_created'"
            ),
            ("activation_step", "INTEGER NOT NULL DEFAULT 1"),
            ("activation_data", "TEXT"),
            ("status_reason", "TEXT"),
            ("deletion_requested_at", "DATETIME"),
        ],

        "workers": [
            ("phone_number", "VARCHAR(20)"),
            ("marital_status", "VARCHAR(20)"),
            ("email", "VARCHAR(150)"),
            ("aadhaar_last4", "VARCHAR(4)"),
            ("aadhaar_verified", "BOOLEAN NOT NULL DEFAULT 0"),
            ("selfie_verified", "BOOLEAN NOT NULL DEFAULT 0"),
            ("selfie_data_url", "TEXT"),
            ("platform_id_url", "TEXT"),
            ("min_daily_income", "BIGINT"),
            ("max_daily_income", "BIGINT"),
            ("working_hours", "FLOAT"),
            ("employment_type", "VARCHAR(20)"),
            ("vehicle_type", "VARCHAR(50)"),
            ("platforms_list", "VARCHAR(255)"),
            ("nominee_name", "VARCHAR(150)"),
            ("nominee_relationship", "VARCHAR(50)"),
            ("nominee_contact", "VARCHAR(20)"),
            ("nominee_dob", "VARCHAR(20)"),
            ("payout_upi_id", "VARCHAR(100)"),
            ("date_of_birth", "VARCHAR(20)"),
            ("gender", "VARCHAR(40)"),
            ("months_on_platform", "INTEGER"),
            ("partner_id", "VARCHAR(100)"),
            ("aadhaar_result", "VARCHAR(50)"),
            ("selfie_ref", "VARCHAR(255)"),
            ("platform_proof_ref", "VARCHAR(255)"),
            (
                "verification_status",
                "VARCHAR(30) NOT NULL DEFAULT 'active'"
            ),
            ("verification_date", "DATETIME"),
            ("verification_note", "TEXT"),
            ("consent_accepted_at", "DATETIME"),
            ("is_v2_profile", "BOOLEAN NOT NULL DEFAULT 0"),
        ],

        "policies": [
            ("risk_part", "BIGINT"),
            ("earnings_part", "BIGINT"),
            ("hours_part", "BIGINT"),
            ("discount_part", "BIGINT"),
            ("checkin_id", "CHAR(32)"),
        ],

        "weekly_checkins": [
            ("review_note", "TEXT"),
        ],
    }

    # Detect whether the application is using PostgreSQL.
    is_postgres = engine.dialect.name == "postgresql"

    # Keep the entire migration process inside this function.
    with engine.begin() as conn:
        inspector = inspect(conn)

        for table, columns in migrations.items():

            if not inspector.has_table(table):
                continue

            existing = {
                col["name"]
                for col in inspector.get_columns(table)
            }

            for col_name, col_type in columns:

                # Do not modify columns that already exist.
                if col_name in existing:
                    continue

                # Convert SQLite-specific data types
                # into PostgreSQL-compatible data types.
                if is_postgres:

                    col_type = col_type.replace(
                        "DATETIME",
                        "TIMESTAMP WITH TIME ZONE"
                    )

                    col_type = col_type.replace(
                        "BOOLEAN NOT NULL DEFAULT 0",
                        "BOOLEAN NOT NULL DEFAULT FALSE"
                    )

                    if col_type == "BIGINT":
                        col_type = "NUMERIC(12,2)"

                    if col_type == "CHAR(32)":
                        col_type = "UUID"

                # Add the missing column without deleting data.
                conn.execute(
                    text(
                        f"ALTER TABLE {table} "
                        f"ADD COLUMN {col_name} {col_type}"
                    )
                )
