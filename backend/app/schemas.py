"""Validate requests and describe public worker and user responses."""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import Platform, ProfileStatus, UserRole


class WorkerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    full_name: str = Field(min_length=1, max_length=150)
    city: str = Field(min_length=1, max_length=100)
    platform: Platform
    average_daily_income: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    experience_days: int = Field(ge=0, strict=True)


class WorkerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    city: str
    platform: Platform
    average_daily_income: Decimal
    experience_days: int
    created_at: datetime

    # Optional extended onboarding fields
    phone_number: str | None = None
    marital_status: str | None = None
    email: str | None = None
    aadhaar_last4: str | None = None
    aadhaar_verified: bool = False
    selfie_verified: bool = False
    selfie_data_url: str | None = None
    platform_id_url: str | None = None
    min_daily_income: Decimal | None = None
    max_daily_income: Decimal | None = None
    working_hours: float | None = 8.0
    employment_type: str | None = "full_time"
    vehicle_type: str | None = "motorcycle"
    platforms_list: str | None = None
    nominee_name: str | None = None
    nominee_relationship: str | None = None
    nominee_contact: str | None = None
    nominee_dob: str | None = None
    payout_upi_id: str | None = None
    date_of_birth: str | None = None
    gender: str | None = None
    months_on_platform: int | None = None
    partner_id: str | None = None
    aadhaar_result: str | None = None
    selfie_ref: str | None = None
    platform_proof_ref: str | None = None
    verification_status: ProfileStatus = ProfileStatus.ACTIVE
    verification_date: datetime | None = None
    verification_note: str | None = None
    is_v2_profile: bool = False

    @field_validator("created_at")
    @classmethod
    def timestamp_in_utc(cls, value: datetime) -> datetime:
        # SQLite drops timezone metadata; all stored timestamps originate in UTC.
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class WorkerOnboardingRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    full_name: str = Field(min_length=1, max_length=150)
    contact_number: str = Field(min_length=10, max_length=15)
    marital_status: str = Field(default="single")
    email: str | None = None
    city: str = Field(min_length=2, max_length=100)
    platforms: list[str] = Field(default_factory=lambda: ["Swiggy"])
    custom_platform: str | None = None
    min_daily_income: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    max_daily_income: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    working_hours: float = Field(default=8.0, ge=1.0, le=24.0)
    employment_type: str = Field(default="full_time")
    vehicle_type: str = Field(default="motorcycle")
    aadhaar_number: str | None = None
    aadhaar_verified: bool = False
    selfie_verified: bool = False
    selfie_data_url: str | None = None
    platform_id_url: str | None = None
    nominee_name: str | None = None
    nominee_relationship: str | None = None
    nominee_contact: str | None = None
    nominee_dob: str | None = None
    payout_upi_id: str | None = None
    date_of_birth: str | None = None
    gender: str | None = None
    months_on_platform: int | None = None
    partner_id: str | None = None
    aadhaar_result: str | None = None
    selfie_ref: str | None = None
    platform_proof_ref: str | None = None
    verification_status: ProfileStatus = ProfileStatus.ACTIVE
    verification_date: datetime | None = None
    verification_note: str | None = None
    is_v2_profile: bool = False


class RegisterRequest(BaseModel):
    """Minimal registration as suggested by mentor: only email and password."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    confirm_password: str | None = None


class AadhaarOtpRequest(BaseModel):
    aadhaar_number: str = Field(min_length=12, max_length=12)


class AadhaarOtpResponse(BaseModel):
    success: bool
    reference_id: str
    message: str
    mock_otp: str


class AadhaarVerifyRequest(BaseModel):
    reference_id: str
    otp: str = Field(min_length=4, max_length=6)


class AadhaarVerifyResponse(BaseModel):
    verified: bool
    name: str
    masked_aadhaar: str
    message: str



class UserLogin(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)


class UserSignUp(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    username: str | None = Field(default=None, min_length=3, max_length=100)
    email: str | None = Field(default=None, min_length=3, max_length=150)
    password: str = Field(min_length=6, max_length=128)
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    city: str | None = Field(default=None, min_length=1, max_length=100)
    platform: Platform | None = None
    average_daily_income: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    experience_days: int | None = Field(default=None, ge=0, strict=True)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    role: UserRole
    worker_id: UUID | None = None
    full_name: str | None = None
    email: str | None = None
    profile_status: ProfileStatus = ProfileStatus.ACCOUNT_CREATED
    activation_step: int = 1
    status_reason: str | None = None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def timestamp_in_utc(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class AuthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: UserPublic
    worker: WorkerResponse | None = None
    token: str
