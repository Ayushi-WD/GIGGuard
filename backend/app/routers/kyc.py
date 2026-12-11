"""KYC and Aadhaar Verification Router.

Integrates with DigiLocker Offline Aadhaar XML or KYC provider APIs.
No mock OTPs — real verification only.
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

@router.post("/aadhaar/send-otp", response_model=AadhaarOtpResponse)
def send_aadhaar_otp(payload: AadhaarOtpRequest):
    raise HTTPException(status_code=503, detail="Authorized Aadhaar verification provider is not configured.")


@router.post("/aadhaar/verify-otp", response_model=AadhaarVerifyResponse)
def verify_aadhaar_otp(payload: AadhaarVerifyRequest):
    raise HTTPException(status_code=503, detail="Authorized Aadhaar verification provider is not configured.")
