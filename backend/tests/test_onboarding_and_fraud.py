from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_minimal_register_and_onboarding_flow(client: TestClient):
    # 1. Minimal register (email + password + confirm_password)
    reg_res = client.post(
        "/auth/register",
        json={
            "email": "rider.test@example.com",
            "password": "securepassword123",
            "confirm_password": "securepassword123",
        },
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["user"]["username"] == "rider.test@example.com"
    assert reg_data["user"]["worker_id"] is None
    assert reg_data["worker"] is None
    token = reg_data["token"]

    # 2. Aadhaar KYC OTP flow
    otp_res = client.post("/kyc/aadhaar/send-otp", json={"aadhaar_number": "123456789012"})
    assert otp_res.status_code == 200
    ref_id = otp_res.json()["reference_id"]
    mock_otp = otp_res.json()["mock_otp"]

    verify_res = client.post(
        "/kyc/aadhaar/verify-otp",
        json={"reference_id": ref_id, "otp": mock_otp},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verified"] is True
    assert verify_res.json()["masked_aadhaar"] == "XXXX-XXXX-9012"

    # 3. Complete Onboarding
    onboard_res = client.post(
        "/workers/onboarding",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "full_name": "Vikram Singh",
            "contact_number": "9876543210",
            "marital_status": "married",
            "email": "rider.test@example.com",
            "city": "Mumbai",
            "platforms": ["Swiggy", "Blinkit"],
            "custom_platform": "Shadowfax",
            "min_daily_income": 600,
            "max_daily_income": 1200,
            "working_hours": 10.0,
            "employment_type": "full_time",
            "vehicle_type": "ev_scooter",
            "aadhaar_number": "123456789012",
            "aadhaar_verified": True,
            "selfie_verified": True,
            "nominee_name": "Priya Singh",
            "nominee_relationship": "Spouse",
            "nominee_contact": "9876500000",
            "nominee_dob": "1995-05-12",
            "payout_upi_id": "vikram@okicici",
        },
    )
    assert onboard_res.status_code == 201
    ob_data = onboard_res.json()
    worker = ob_data["worker"]
    assert worker is not None
    assert worker["full_name"] == "Vikram Singh"
    assert Decimal(worker["average_daily_income"]) == Decimal("900.00")
    assert worker["aadhaar_verified"] is True
    assert worker["selfie_verified"] is True
    assert worker["nominee_name"] == "Priya Singh"
    assert worker["payout_upi_id"] == "vikram@okicici"
    assert "Shadowfax" in worker["platforms_list"]


def test_admin_analytics_and_operations(client: TestClient):
    # Test analytics endpoint
    res = client.get("/admin/analytics")
    assert res.status_code == 200
    data = res.json()
    assert "loss_ratio" in data
    assert "fraud_rate" in data
    assert "total_workers" in data

    # Test review queue
    q_res = client.get("/claims/review-queue")
    assert q_res.status_code == 200
    assert isinstance(q_res.json(), list)

    # Test policy expiry endpoint
    exp_res = client.post("/admin/policies/expire")
    assert exp_res.status_code == 200
    assert "expired_policies" in exp_res.json()

    # Test weather poll endpoint
    poll_res = client.post("/admin/weather/poll")
    assert poll_res.status_code == 200
    assert "cities_checked" in poll_res.json()

    # Test flood declare endpoint
    dec_res = client.post(
        "/admin/disruptions/declare",
        json={"city": "Mumbai", "disruption_type": "flood", "value": 1, "duration_hours": 8},
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["triggered"] is True
