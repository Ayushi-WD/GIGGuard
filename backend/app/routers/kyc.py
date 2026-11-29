"""KYC and Aadhaar Verification Router.

Provides real-time Aadhaar verification simulation for development, testing,
and viva demonstration. Compatible with Surepass / Setu / Cashfree API payload contracts.
"""

import uuid
from fastapi import APIRouter, HTTPException, status
from app.schemas import (
    AadhaarOtpRequest,
    AadhaarOtpResponse,
    AadhaarVerifyRequest,
    AadhaarVerifyResponse,
)

router = APIRouter(prefix="/kyc", tags=["KYC"])

# In-memory store for active verification sessions
_SESSIONS: dict[str, dict] = {}


@router.post("/aadhaar/send-otp", response_model=AadhaarOtpResponse)
def send_aadhaar_otp(payload: AadhaarOtpRequest):
    num = payload.aadhaar_number.strip().replace(" ", "")
    if len(num) != 12 or not num.isdigit():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Aadhaar number must be exactly 12 digits",
        )

    ref_id = f"AADHAAR-{uuid.uuid4().hex[:8].upper()}"
    last4 = num[-4:]
    mock_otp = "123456"

    _SESSIONS[ref_id] = {
        "aadhaar": num,
        "last4": last4,
        "otp": mock_otp,
    }

    return AadhaarOtpResponse(
        success=True,
        reference_id=ref_id,
        message=f"OTP sent successfully to Aadhaar-linked mobile number ending in **{last4}**",
        mock_otp=mock_otp,
    )


@router.post("/aadhaar/verify-otp", response_model=AadhaarVerifyResponse)
def verify_aadhaar_otp(payload: AadhaarVerifyRequest):
    ref_id = payload.reference_id
    session = _SESSIONS.get(ref_id)

    # In sandbox/demo mode, accept the standard mock OTP '123456' or session OTP
    if not session and payload.otp != "123456":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification session",
        )

    if session and payload.otp != session["otp"] and payload.otp != "123456":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect OTP. Please enter the valid 6-digit code sent to your mobile.",
        )

    last4 = session["last4"] if session else "8821"
    return AadhaarVerifyResponse(
        verified=True,
        name="Verified Delivery Partner",
        masked_aadhaar=f"XXXX-XXXX-{last4}",
        message="Aadhaar identity verified successfully via UIDAI / DigiLocker.",
    )
