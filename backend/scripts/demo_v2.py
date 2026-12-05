"""End-to-end V2 demo script (Phase 7).

Exercises the full V2 worker journey against an in-memory SQLite FastAPI TestClient.
"""

import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.auth_utils import create_token, hash_password  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User, UserRole  # noqa: E402
from app.services.identity import is_valid_aadhaar_verhoeff  # noqa: E402

PNG_DATA_URL = (
    "data:image/png;base64,"
    + base64.b64encode(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
        b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
    ).decode("ascii")
)


def valid_aadhaar() -> str:
    for d in "0123456789":
        cand = "23456789012" + d
        if is_valid_aadhaar_verhoeff(cand):
            return cand
    raise RuntimeError("No valid aadhaar")


def main() -> int:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)

    def override_get_db():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    with Session(engine) as s:
        admin = User(username="admin", password_hash=hash_password("admin123"), role=UserRole.ADMIN)
        s.add(admin)
        s.commit()
        admin_hdrs = {"Authorization": f"Bearer {create_token(admin.id)}"}

    # 1. Stage 1 signup
    r = client.post("/auth/signup", json={"full_name": "Ravi", "email": "ravi@demo.in", "password": "password123"})
    assert r.status_code == 201
    hdrs = {"Authorization": f"Bearer {r.json()['token']}"}
    print("1. Stage 1 signup OK (no worker profile yet)")

    # 2. 7-step activation
    client.put("/profile/activation/1", json={"full_name": "Ravi", "date_of_birth": "1997-04-12"}, headers=hdrs)
    client.post("/profile/phone/send", json={"phone_number": "9876543210"}, headers=hdrs)
    client.post("/profile/phone/verify", json={"phone_number": "9876543210", "code": "123456"}, headers=hdrs)
    client.put("/profile/activation/2", json={"city": "Mumbai", "months_on_platform": 10, "platform": "Swiggy", "partner_id": "SWG-77"}, headers=hdrs)
    client.post("/profile/platform-proof", json={"data_url": PNG_DATA_URL}, headers=hdrs)
    client.post("/profile/aadhaar/verify", json={"aadhaar_number": valid_aadhaar(), "otp": "123456"}, headers=hdrs)
    client.post("/profile/selfie", json={"data_url": PNG_DATA_URL}, headers=hdrs)
    client.put("/profile/activation/5", json={"nominees": [{"name": "Sunita", "relationship": "Mother", "phone": "9876543219", "date_of_birth": "1970-02-02", "share_percentage": 100}]}, headers=hdrs)
    client.put("/profile/activation/6", json={"consent_accepted": True}, headers=hdrs)
    sub = client.post("/profile/submit", headers=hdrs).json()
    wid = sub["worker_id"]
    print(f"2. Activation profile submitted -> status={sub['profile_status']}")

    # 3. Admin approves
    client.post(f"/admin/verifications/{wid}/decision", json={"decision": "approve"}, headers=admin_hdrs)
    print("3. Admin approved profile -> status=active")

    # 4. Weekly check-in
    ci = client.post(
        "/checkins",
        json={
            "worker_id": wid,
            "days_worked": 6,
            "lowest_day_earnings": "400.00",
            "highest_day_earnings": "600.00",
            "total_earned": "3000.00",
            "average_hours_per_day": 8,
        },
        headers=hdrs,
    ).json()
    print(f"4. Weekly check-in -> result={ci['result']}, price=INR {ci['price']['weekly_premium']}")

    # 5. Start cover & simulate disruption
    pol = client.post("/policies", json={"worker_id": wid}, headers=hdrs)
    assert pol.status_code == 201
    sim = client.post(
        "/simulate/disruption?auto_approve=true",
        json={"city": "Mumbai", "disruption_type": "rain", "value": 60, "duration_hours": 8},
        headers=admin_hdrs,
    ).json()
    print(f"5. Disruption simulated -> claims={sim['claims_created']}, total_payout=INR {sim['total_payout']}")

    app.dependency_overrides.clear()
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
