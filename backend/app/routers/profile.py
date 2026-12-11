"""V2 Profile status, 7-step activation wizard, identity checks, and support callbacks."""

import json
import logging
import os
import secrets
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditLog,
    CallbackRequest,
    Nominee,
    Platform,
    ProfileStatus,
    User,
    Worker,
)
from app.security import get_current_user
from app.services.identity import (
    calculate_age_years,
    is_valid_aadhaar_verhoeff,
    save_private_data_url,
)
from app.services.otp_delivery import send_verification_code, verify_code

router = APIRouter(tags=["Profile"])
DatabaseSession = Annotated[Session, Depends(get_db)]

logger = logging.getLogger("gigguard.otp")

STEP_NAMES = {
    1: "about",
    2: "work",
    3: "identity",
    4: "selfie",
    5: "contact",
    6: "consent",
    7: "submit",
}
NAME_TO_STEP = {v: k for k, v in STEP_NAMES.items()}

SUPPORTED_CITIES = [
    "Mumbai",
    "Delhi",
    "Bengaluru",
    "Hyderabad",
    "Chennai",
    "Kolkata",
    "Pune",
    "Ahmedabad",
    "Jaipur",
    "Lucknow",
]

# In-memory simulated OTP store (keyed by user_id -> {phone, code})
_PHONE_OTPS: dict[str, dict[str, str]] = {}
_AADHAAR_OTPS: dict[str, dict[str, str]] = {}


def _require_user(user: User | None) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please log in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def _load_draft(user: User) -> dict[str, Any]:
    if not user.activation_data:
        return {}
    try:
        parsed = json.loads(user.activation_data)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _save_draft(user: User, draft: dict[str, Any]) -> None:
    user.activation_data = json.dumps(draft)


def phone_verification_required() -> bool:
    return os.getenv("PHONE_VERIFICATION_REQUIRED", "true").lower() not in ("false", "0", "no")


class ProfileStatusOut(BaseModel):
    profile_status: ProfileStatus
    activation_step: int
    next_step_name: str
    worker_id: str | None = None
    full_name: str | None = None
    email: str | None = None
    status_reason: str | None = None
    saved_data: dict[str, Any] = Field(default_factory=dict)
    supported_cities: list[str] = Field(default_factory=lambda: SUPPORTED_CITIES)
    phone_verification_required: bool = Field(default_factory=phone_verification_required)


class PhoneSendRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    phone_number: str = Field(min_length=10, max_length=15)


class PhoneVerifyRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    phone_number: str = Field(min_length=10, max_length=15)
    code: str = Field(min_length=6, max_length=6)


class AadhaarVerifyV2Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    aadhaar_number: str = Field(min_length=12, max_length=16)
    otp: str | None = Field(default=None, min_length=6, max_length=6)


class ImageUploadPayload(BaseModel):
    data_url: str = Field(min_length=10)


class CallbackPayload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    phone_number: str | None = Field(default=None, max_length=20)
    screen: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=500)


@router.get("/profile/status", response_model=ProfileStatusOut)
def get_profile_status(
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    draft = _load_draft(current)
    # Prefill full_name and email from Stage 1
    if current.full_name and "full_name" not in draft:
        draft["full_name"] = current.full_name
    if current.email and "email" not in draft:
        draft["email"] = current.email

    step = max(1, min(7, current.activation_step or 1))
    return ProfileStatusOut(
        profile_status=current.profile_status,
        activation_step=step,
        next_step_name=STEP_NAMES.get(step, "about"),
        worker_id=str(current.worker_id) if current.worker_id else None,
        full_name=current.full_name,
        email=current.email,
        status_reason=current.status_reason,
        saved_data=draft,
    )


@router.put("/profile/activation/{step}", response_model=ProfileStatusOut)
def save_activation_step(
    step: str,
    payload: dict[str, Any],
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    if step.isdigit():
        step_num = int(step)
    else:
        step_num = NAME_TO_STEP.get(step.strip().lower(), 0)
    if step_num < 1 or step_num > 7:
        raise HTTPException(status_code=422, detail="Step must be between 1 and 7")

    draft = _load_draft(current)

    # Validate step-specific rules if provided
    if step_num == 1 and payload.get("date_of_birth"):
        try:
            age = calculate_age_years(str(payload["date_of_birth"]))
        except ValueError:
            raise HTTPException(status_code=422, detail="Please enter a valid date of birth (YYYY-MM-DD).")
        if age < 18:
            raise HTTPException(status_code=422, detail="You must be 18 or older to apply for cover.")

    if step_num == 1 and payload.get("phone_number"):
        phone = str(payload["phone_number"]).strip()
        digits = "".join(ch for ch in phone if ch.isdigit())
        if len(digits) != 10:
            raise HTTPException(status_code=422, detail="Phone number must be exactly 10 digits.")
        # Reject sequential ascending/descending (1234567890, 9876543210, etc.)
        asc = "0123456789"
        desc = "9876543210"
        for i in range(0, 91):
            if digits == asc[i:i+10] or digits == desc[i:i+10]:
                raise HTTPException(status_code=422, detail="Please enter a valid phone number.")
        # Reject all same digits (1111111111, 2222222222, etc.)
        if len(set(digits)) == 1:
            raise HTTPException(status_code=422, detail="Please enter a valid phone number.")

    if step_num == 2 and payload.get("city"):
        city_val = str(payload["city"]).strip()
        if city_val.lower() not in {c.lower() for c in SUPPORTED_CITIES}:
            raise HTTPException(
                status_code=422,
                detail=f"Please choose a supported city: {', '.join(SUPPORTED_CITIES)}.",
            )

    if step_num == 5 and "nominees" in payload:
        nominees = payload.get("nominees") or []
        if not isinstance(nominees, list) or not (1 <= len(nominees) <= 2):
            raise HTTPException(status_code=422, detail="Please add 1 or 2 people we can contact.")
        total_share = sum(int(n.get("share_percentage", 100)) for n in nominees)
        if total_share != 100:
            raise HTTPException(status_code=422, detail="Shares must add up to 100%.")

    # Never store full Aadhaar in draft
    # Verification state is set only by server-side verification/upload routes.
    allowed = {
        1: {"full_name", "date_of_birth", "phone_number", "gender", "marital_status"},
        2: {"city", "months_on_platform", "platforms", "platform", "partner_id"},
        3: set(), 4: set(), 5: {"nominees"}, 6: {"consent_accepted"}, 7: set(),
    }
    clean_payload = {k: v for k, v in payload.items() if k in allowed[step_num]}
    if step_num == 1 and "phone_number" in clean_payload:
        phone = "".join(ch for ch in str(clean_payload["phone_number"]) if ch.isdigit())
        if draft.get("phone_number") != phone:
            draft["phone_verified"] = False
        if phone_verification_required() and not draft.get("phone_verified"):
            raise HTTPException(status_code=422, detail="Verify your phone number before continuing.")
        clean_payload["phone_number"] = phone
    draft.update(clean_payload)
    _save_draft(current, draft)

    if current.profile_status in (ProfileStatus.ACCOUNT_CREATED, ProfileStatus.NEEDS_ATTENTION):
        current.profile_status = ProfileStatus.IN_PROGRESS
    current.activation_step = max(current.activation_step or 1, min(7, step_num + 1))

    db.add(current)
    db.commit()
    db.refresh(current)
    return ProfileStatusOut(
        profile_status=current.profile_status,
        activation_step=current.activation_step,
        next_step_name=STEP_NAMES.get(current.activation_step, "submit"),
        worker_id=str(current.worker_id) if current.worker_id else None,
        full_name=current.full_name,
        email=current.email,
        status_reason=current.status_reason,
        saved_data=draft,
    )


@router.post("/profile/phone/send")
def send_phone_code(
    payload: PhoneSendRequest,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    digits = "".join(ch for ch in payload.phone_number if ch.isdigit())
    if len(digits) < 10:
        raise HTTPException(status_code=422, detail="That number doesn't look right. Want to try again?")
    try:
        # Email delivery does not prove possession of the phone number.
        return send_verification_code(user_id=str(current.id), phone=digits)
    except (ValueError, OSError):
        raise HTTPException(status_code=503, detail="SMS verification is unavailable. Configure a working SMS or WhatsApp provider.")


@router.post("/profile/phone/verify")
def verify_phone_code(
    payload: PhoneVerifyRequest,
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    digits = "".join(ch for ch in payload.phone_number if ch.isdigit())
    if not verify_code(user_id=str(current.id), phone=digits, code=payload.code):
        raise HTTPException(status_code=400, detail="That code didn't match or expired. Want to try again?")

    draft = _load_draft(current)
    draft["phone_number"] = digits
    draft["phone_verified"] = True
    _save_draft(current, draft)
    db.add(current)
    db.commit()
    return {"verified": True, "phone_number": digits}


@router.post("/profile/aadhaar/verify")
def verify_aadhaar_v2(
    payload: AadhaarVerifyV2Request,
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    digits = "".join(ch for ch in payload.aadhaar_number if ch.isdigit())
    if not is_valid_aadhaar_verhoeff(digits):
        raise HTTPException(
            status_code=422,
            detail="That 12-digit number didn't pass the check. Please check each digit and try again.",
        )

    last4 = digits[-4:]
    masked = f"XXXX-XXXX-{last4}"

    # There is no authorized KYC provider in this project. A checksum is
    # not identity verification. Record the result for manual review only.
    draft = _load_draft(current)
    draft["aadhaar_last4"] = last4
    draft["aadhaar_verified"] = False
    draft["aadhaar_result"] = "checksum_only"
    _save_draft(current, draft)
    db.commit()
    return {
        "otp_sent": False, "verified": False, "check_completed": True,
        "masked_aadhaar": masked, "aadhaar_last4": last4,
        "result": "checksum_only",
        "message": "Format check passed; identity is not verified. Manual review required.",
    }


@router.post("/profile/selfie")
def upload_selfie(
    payload: ImageUploadPayload,
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    try:
        ref, quality = save_private_data_url("selfies", str(current.id), payload.data_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    draft = _load_draft(current)
    draft["selfie_ref"] = ref
    draft["selfie_verified"] = True
    _save_draft(current, draft)
    db.add(current)
    db.commit()
    return {"uploaded": True, "selfie_ref": ref, "quality": quality}


@router.post("/profile/platform-proof")
def upload_platform_proof(
    payload: ImageUploadPayload,
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    try:
        ref, quality = save_private_data_url("proofs", str(current.id), payload.data_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    draft = _load_draft(current)
    draft["platform_proof_ref"] = ref
    _save_draft(current, draft)
    db.add(current)
    db.commit()
    return {"uploaded": True, "platform_proof_ref": ref, "quality": quality}


@router.post("/profile/submit", response_model=ProfileStatusOut)
def submit_activation_profile(
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    draft = _load_draft(current)

    full_name = str(draft.get("full_name") or current.full_name or "").strip()
    dob = str(draft.get("date_of_birth") or "").strip()
    phone = str(draft.get("phone_number") or "").strip()
    city = str(draft.get("city") or "").strip()
    platform_list = draft.get("platforms") or []
    if isinstance(platform_list, str):
        platform_list = [p.strip() for p in platform_list.split(",") if p.strip()]
    elif not isinstance(platform_list, list):
        platform_list = [str(draft.get("platform") or "Swiggy").strip()]
    # Primary platform for the enum column: first recognized platform, else Swiggy
    primary_platform_name = "Swiggy"
    for p in platform_list:
        p_clean = p.strip().capitalize()
        if p_clean in Platform._value2member_map_:
            primary_platform_name = p_clean
            break
    platform_raw = primary_platform_name
    partner_id = str(draft.get("partner_id") or "").strip()
    months = draft.get("months_on_platform")
    aadhaar_last4 = draft.get("aadhaar_last4")
    selfie_ref = draft.get("selfie_ref")
    platform_proof_ref = draft.get("platform_proof_ref")
    nominees = draft.get("nominees") or []
    consent = bool(draft.get("consent_accepted"))

    missing = []
    if not full_name:
        missing.append("full name")
    if not dob:
        missing.append("date of birth")
    if not phone or (phone_verification_required() and not draft.get("phone_verified")):
        missing.append("verified phone number" if phone_verification_required() else "phone number")
    if not city:
        missing.append("city")
    if months is None:
        missing.append("months on platform")
    if not partner_id or not platform_proof_ref:
        missing.append("partner ID and screenshot")
    if not aadhaar_last4 or draft.get("aadhaar_result") not in ("checksum_only", "verified"):
        missing.append("identity format check")
    if not selfie_ref:
        missing.append("selfie")
    if not nominees:
        missing.append("person we can contact")
    if not consent:
        missing.append("consent")

    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Please complete these before sending: {', '.join(missing)}.",
        )

    try:
        platform_enum = Platform(platform_raw)
    except ValueError:
        platform_enum = Platform.SWIGGY

    months_int = max(0, int(months))
    exp_days = months_int * 30
    now = datetime.now(timezone.utc)

    worker = db.get(Worker, current.worker_id) if current.worker_id else None
    if worker is None:
        worker = Worker(
            full_name=full_name,
            city=city,
            platform=platform_enum,
            average_daily_income=Decimal("500.00"),
            experience_days=exp_days,
            is_v2_profile=True,
        )
        db.add(worker)
        db.flush()
    else:
        worker.full_name = full_name
        worker.city = city
        worker.platform = platform_enum
        worker.experience_days = exp_days
        worker.is_v2_profile = True

    worker.phone_number = phone
    worker.email = current.email or draft.get("email")
    worker.date_of_birth = dob
    worker.gender = draft.get("gender")
    worker.marital_status = draft.get("marital_status")
    worker.months_on_platform = months_int
    worker.partner_id = partner_id
    worker.platforms_list = ", ".join(platform_list)
    worker.aadhaar_last4 = str(aadhaar_last4)[-4:]
    worker.aadhaar_verified = False
    worker.aadhaar_result = "checksum_only"
    worker.selfie_ref = selfie_ref
    worker.selfie_verified = True
    worker.platform_proof_ref = platform_proof_ref
    worker.verification_status = ProfileStatus.UNDER_REVIEW
    worker.verification_note = None
    worker.consent_accepted_at = now

    # Replace nominees
    db.execute(delete(Nominee).where(Nominee.worker_id == worker.id))
    for n in nominees:
        db.add(
            Nominee(
                worker_id=worker.id,
                name=str(n["name"]).strip(),
                relationship=str(n["relationship"]).strip(),
                phone=str(n["phone"]).strip(),
                date_of_birth=str(n["date_of_birth"]).strip(),
                share_percentage=int(n.get("share_percentage", 100)),
            )
        )
    if nominees:
        worker.nominee_name = str(nominees[0]["name"]).strip()
        worker.nominee_relationship = str(nominees[0]["relationship"]).strip()
        worker.nominee_contact = str(nominees[0]["phone"]).strip()
        worker.nominee_dob = str(nominees[0]["date_of_birth"]).strip()

    current.worker_id = worker.id
    current.profile_status = ProfileStatus.UNDER_REVIEW
    current.status_reason = None
    current.activation_step = 7

    db.add(
        AuditLog(
            actor_user_id=current.id,
            action="profile_submitted",
            target_type="worker",
            target_id=str(worker.id),
        )
    )
    db.commit()
    db.refresh(current)

    return ProfileStatusOut(
        profile_status=current.profile_status,
        activation_step=current.activation_step,
        next_step_name="submit",
        worker_id=str(worker.id),
        full_name=current.full_name,
        email=current.email,
        status_reason=None,
        saved_data=draft,
    )


@router.post("/profile/deletion-request")
def request_data_deletion(
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    current = _require_user(user)
    now = datetime.now(timezone.utc)
    current.deletion_requested_at = now
    db.add(
        AuditLog(
            actor_user_id=current.id,
            action="deletion_requested",
            target_type="user",
            target_id=str(current.id),
            reason="Worker requested personal data deletion",
        )
    )
    db.commit()
    return {
        "requested": True,
        "requested_at": now.isoformat(),
        "message": "We received your request to delete your data. Our team will confirm within 7 days.",
    }


@router.post("/support/callback")
def request_callback(
    payload: CallbackPayload,
    db: DatabaseSession,
    user: User | None = Depends(get_current_user),
):
    phone = payload.phone_number
    if not phone and user and user.worker_id:
        worker = db.get(Worker, user.worker_id)
        if worker:
            phone = worker.phone_number
    req = CallbackRequest(
        user_id=user.id if user else None,
        worker_id=user.worker_id if user else None,
        phone_number=phone,
        screen=payload.screen,
        note=payload.note,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return {
        "id": str(req.id),
        "expected_callback_window": req.expected_callback_window,
        "message": f"Got it. Someone from our team will call you {req.expected_callback_window.lower()}.",
    }
