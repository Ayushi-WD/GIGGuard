"""Comprehensive tests for GIG-Guard V2 specification (Section 14)."""

import base64
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth_utils import create_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import (
    CheckinResult,
    Claim,
    ClaimStatus,
    Payout,
    Platform,
    Policy,
    ProfileStatus,
    User,
    UserRole,
    Worker,
)
from app.services.identity import is_valid_aadhaar_verhoeff
from app.services.pricing_v2 import calculate_v2_premium

# Minimal valid 1x1 PNG data URL (>= 32 bytes)
SAMPLE_PNG_DATA_URL = (
    "data:image/png;base64,"
    + base64.b64encode(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
        b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
    ).decode("ascii")
)


def make_valid_aadhaar(prefix11: str = "23456789012") -> str:
    """Compute a valid 12-digit Verhoeff Aadhaar starting with prefix11."""
    for d in "0123456789":
        cand = prefix11 + d
        if is_valid_aadhaar_verhoeff(cand):
            return cand
    raise RuntimeError("No valid check digit found")


@pytest.fixture
def ctx():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app), engine
    app.dependency_overrides.clear()
    engine.dispose()


def _admin_headers(engine) -> dict[str, str]:
    with Session(engine) as s:
        admin = User(
            username=f"admin-{uuid4().hex[:6]}",
            password_hash=hash_password("admin123"),
            role=UserRole.ADMIN,
        )
        s.add(admin)
        s.commit()
        return {"Authorization": f"Bearer {create_token(admin.id)}"}


# ---------------------------------------------------------------------------
# 1. Pricing V2: fairness, bounds, and worked examples
# ---------------------------------------------------------------------------

def test_v2_price_worked_examples():
    ex1 = calculate_v2_premium(risk_score=20, checked_income=250, hours_per_day=4, clean_weeks_streak=16)
    assert ex1.total_premium == Decimal("43.00")

    ex2 = calculate_v2_premium(risk_score=35, checked_income=350, hours_per_day=7, clean_weeks_streak=0)
    assert ex2.total_premium == Decimal("64.00")

    ex3 = calculate_v2_premium(risk_score=70, checked_income=600, hours_per_day=10, clean_weeks_streak=8)
    assert ex3.total_premium == Decimal("86.00")


def test_v2_price_identical_when_gender_or_marital_status_changes(ctx):
    client, engine = ctx
    with Session(engine) as s:
        w1 = Worker(
            full_name="A", city="Mumbai", platform=Platform.SWIGGY,
            average_daily_income=Decimal("500.00"), experience_days=180,
            gender="Female", marital_status="Married",
        )
        w2 = Worker(
            full_name="A", city="Mumbai", platform=Platform.SWIGGY,
            average_daily_income=Decimal("500.00"), experience_days=180,
            gender="Male", marital_status="Single",
        )
        s.add_all([w1, w2])
        s.commit()
        q1 = client.get(f"/pricing/quote/{w1.id}").json()
        q2 = client.get(f"/pricing/quote/{w2.id}").json()
        assert q1["weekly_premium"] == q2["weekly_premium"]
        assert q1["breakdown"] == q2["breakdown"]


@pytest.mark.parametrize("risk,inc,hrs,streak", [
    (-50, -100, -5, -10),
    (0, 0, 0, 100),
    (100, 999999, 24, 0),
    (50, None, None, 0),
    (999, 50000, 16, 0),
])
def test_v2_price_always_between_35_and_110(risk, inc, hrs, streak):
    res = calculate_v2_premium(
        risk_score=risk,
        checked_income=inc,
        hours_per_day=hrs,
        clean_weeks_streak=streak,
    )
    assert Decimal("35.00") <= res.total_premium <= Decimal("110.00")


# ---------------------------------------------------------------------------
# 2. Aadhaar Verhoeff checksum & never storing full number
# ---------------------------------------------------------------------------

def test_aadhaar_verhoeff_and_no_full_storage(ctx):
    client, engine = ctx
    valid = make_valid_aadhaar("23456789012")
    wrong = valid[:-1] + str((int(valid[-1]) + 1) % 10)
    assert is_valid_aadhaar_verhoeff(valid) is True
    assert is_valid_aadhaar_verhoeff(wrong) is False
    assert is_valid_aadhaar_verhoeff("123456789012") is False  # starts with 1

    # Sign up Stage 1
    res = client.post(
        "/auth/signup",
        json={"full_name": "Raju", "email": "raju@example.com", "password": "password123"},
    )
    assert res.status_code == 201
    token = res.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Wrong Aadhaar refused
    bad = client.post("/profile/aadhaar/verify", json={"aadhaar_number": wrong}, headers=headers)
    assert bad.status_code == 422

    # Valid Aadhaar accepted & verified
    good = client.post(
        "/profile/aadhaar/verify",
        json={"aadhaar_number": valid, "otp": "123456"},
        headers=headers,
    )
    assert good.status_code == 200
    assert good.json()["verified"] is True
    assert good.json()["aadhaar_last4"] == valid[-4:]

    # Full Aadhaar is never stored in DB
    with Session(engine) as s:
        user = s.scalar(select(User).where(User.username == "raju@example.com"))
        assert valid not in (user.activation_data or "")
        assert valid[-4:] in (user.activation_data or "")


# ---------------------------------------------------------------------------
# 3. Stage 1 signup -> 7-step activation -> admin review -> active -> policy
# ---------------------------------------------------------------------------

def test_worker_cannot_start_cover_without_active_profile(ctx):
    client, engine = ctx
    # 1. Stage 1 signup
    signup = client.post(
        "/auth/signup",
        json={"full_name": "Meera", "email": "meera@example.com", "password": "password123"},
    )
    assert signup.status_code == 201
    assert signup.json()["worker"] is None
    headers = {"Authorization": f"Bearer {signup.json()['token']}"}

    # 2. Save & resume steps 1..6
    assert client.put(
        "/profile/activation/1",
        json={"full_name": "Meera", "date_of_birth": "1998-05-10", "gender": "Female"},
        headers=headers,
    ).status_code == 200
    assert client.post("/profile/phone/send", json={"phone_number": "9876543210"}, headers=headers).status_code == 200
    assert client.post("/profile/phone/verify", json={"phone_number": "9876543210", "code": "123456"}, headers=headers).status_code == 200

    assert client.put(
        "/profile/activation/2",
        json={"city": "Mumbai", "months_on_platform": 12, "platform": "Swiggy", "partner_id": "SWG-101"},
        headers=headers,
    ).status_code == 200
    assert client.post("/profile/platform-proof", json={"data_url": SAMPLE_PNG_DATA_URL}, headers=headers).status_code == 200

    valid_aadhaar = make_valid_aadhaar("34567890123")
    assert client.post("/profile/aadhaar/verify", json={"aadhaar_number": valid_aadhaar, "otp": "123456"}, headers=headers).status_code == 200
    assert client.post("/profile/selfie", json={"data_url": SAMPLE_PNG_DATA_URL}, headers=headers).status_code == 200

    assert client.put(
        "/profile/activation/5",
        json={"nominees": [{"name": "Sita", "relationship": "Mother", "phone": "9876543211", "date_of_birth": "1972-01-01", "share_percentage": 100}]},
        headers=headers,
    ).status_code == 200
    assert client.put("/profile/activation/6", json={"consent_accepted": True}, headers=headers).status_code == 200

    # Check status mid-way & submit
    submit = client.post("/profile/submit", headers=headers)
    assert submit.status_code == 200
    assert submit.json()["profile_status"] == "under_review"
    worker_id = submit.json()["worker_id"]

    # Cannot start cover while under_review
    blocked = client.post("/policies", json={"worker_id": worker_id}, headers=headers)
    assert blocked.status_code == 403

    # Admin sees it in queue and approves
    admin_hdrs = _admin_headers(engine)
    queue = client.get("/admin/verifications", headers=admin_hdrs).json()
    assert len(queue["profiles"]) == 1
    assert queue["profiles"][0]["worker_id"] == worker_id

    dec = client.post(
        f"/admin/verifications/{worker_id}/decision",
        json={"decision": "approve"},
        headers=admin_hdrs,
    )
    assert dec.status_code == 200
    assert dec.json()["verification_status"] == "active"

    # Still needs weekly check-in before starting cover
    no_checkin = client.post("/policies", json={"worker_id": worker_id}, headers=headers)
    assert no_checkin.status_code == 400

    # Submit weekly check-in -> now cover can start!
    ci = client.post(
        "/checkins",
        json={
            "worker_id": worker_id,
            "days_worked": 6,
            "lowest_day_earnings": "400.00",
            "highest_day_earnings": "700.00",
            "total_earned": "3000.00",
            "average_hours_per_day": 8,
        },
        headers=headers,
    )
    assert ci.status_code == 201
    assert ci.json()["result"] == "looks_good"
    assert Decimal("35.00") <= Decimal(ci.json()["price"]["weekly_premium"]) <= Decimal("110.00")

    ok = client.post("/policies", json={"worker_id": worker_id}, headers=headers)
    assert ok.status_code == 201


# ---------------------------------------------------------------------------
# 4. Check-in rules, consistency notes, income cap, held claims
# ---------------------------------------------------------------------------

def test_checkin_rules_and_consistency_notes(ctx):
    client, engine = ctx
    with Session(engine) as s:
        w = Worker(
            full_name="Dev", city="Delhi", platform=Platform.ZOMATO,
            average_daily_income=Decimal("500.00"), experience_days=120,
        )
        s.add(w)
        s.commit()
        wid = str(w.id)

    # Lowest > highest refused (422)
    bad = client.post(
        "/checkins",
        json={
            "worker_id": wid,
            "days_worked": 5,
            "lowest_day_earnings": "800.00",
            "highest_day_earnings": "400.00",
            "total_earned": "2500.00",
            "average_hours_per_day": 7,
        },
    )
    assert bad.status_code == 422

    # First week > 1000 -> needs_quick_look & capped at 1500
    w1 = client.post(
        "/checkins",
        json={
            "worker_id": wid,
            "week_start": (date.today() - timedelta(days=21)).isoformat(),
            "days_worked": 5,
            "lowest_day_earnings": "1200.00",
            "highest_day_earnings": "2200.00",
            "total_earned": "9000.00",  # 1800/day -> capped at 1500
            "average_hours_per_day": 8,
        },
    )
    assert w1.status_code == 201
    assert w1.json()["result"] == "needs_quick_look"
    assert Decimal(w1.json()["checkin"]["checked_income_used"]) == Decimal("1500.00")

    # Week 2: total outside [low*days, high*days] + >60% change -> small_note
    w2 = client.post(
        "/checkins",
        json={
            "worker_id": wid,
            "week_start": (date.today() - timedelta(days=14)).isoformat(),
            "days_worked": 5,
            "lowest_day_earnings": "300.00",
            "highest_day_earnings": "400.00",
            "total_earned": "1000.00",  # < 300*5=1500 and < 40% of 1500
            "average_hours_per_day": 10,  # 200/hr -> ok, or 1000/5=200 -> 20/hr < 30!
        },
    )
    assert w2.status_code == 201
    assert w2.json()["result"] == "small_note"
    assert len(w2.json()["notes"]) >= 2


def test_income_cap_and_held_claim_release(ctx):
    client, engine = ctx
    with Session(engine) as s:
        w = Worker(
            full_name="Arjun", city="Mumbai", platform=Platform.ZEPTO,
            average_daily_income=Decimal("500.00"), experience_days=200,
            is_v2_profile=True, verification_status=ProfileStatus.ACTIVE,
        )
        s.add(w)
        s.flush()
        p = Policy(
            worker_id=w.id,
            week_start=date.today() - timedelta(days=1),
            week_end=date.today() + timedelta(days=5),
            premium=Decimal("64.00"),
            risk_score=35.0,
        )
        s.add(p)
        s.commit()
        wid = str(w.id)

    # Trigger disruption while check-in is missing -> claim created ON_HOLD
    sim = client.post(
        "/simulate/disruption",
        json={"city": "Mumbai", "disruption_type": "rain", "value": 60, "duration_hours": 8},
    )
    assert sim.status_code == 200
    claims = client.get(f"/claims/worker/{wid}").json()
    assert len(claims) == 1
    assert claims[0]["status"] == "on_hold"
    assert client.get(f"/payouts/worker/{wid}").json() == []

    # Submit valid check-in -> held claim is released and paid!
    ci = client.post(
        "/checkins",
        json={
            "worker_id": wid,
            "days_worked": 6,
            "lowest_day_earnings": "450.00",
            "highest_day_earnings": "650.00",
            "total_earned": "3600.00",  # 600/day
            "average_hours_per_day": 8,
        },
    )
    assert ci.status_code == 201
    assert ci.json()["released_claims"] == 1

    claims_after = client.get(f"/claims/worker/{wid}").json()
    assert claims_after[0]["status"] == "approved"
    payouts = client.get(f"/payouts/worker/{wid}").json()
    assert len(payouts) == 1
    # 600 * 70% * 0.75 = 315.00
    assert Decimal(payouts[0]["amount"]) == Decimal("315.00")


# ---------------------------------------------------------------------------
# 5. Privacy & access control (Section 12 & 14)
# ---------------------------------------------------------------------------

def test_privacy_worker_or_admin_only(ctx, monkeypatch):
    client, engine = ctx
    monkeypatch.setenv("AUTH_ENFORCED", "true")

    with Session(engine) as s:
        w1 = Worker(full_name="W1", city="Mumbai", platform=Platform.SWIGGY,
                    average_daily_income=Decimal("500.00"), experience_days=100)
        w2 = Worker(full_name="W2", city="Delhi", platform=Platform.ZOMATO,
                    average_daily_income=Decimal("500.00"), experience_days=100)
        s.add_all([w1, w2])
        s.flush()
        u1 = User(username="u1", password_hash=hash_password("pw"), role=UserRole.WORKER, worker_id=w1.id)
        u2 = User(username="u2", password_hash=hash_password("pw"), role=UserRole.WORKER, worker_id=w2.id)
        s.add_all([u1, u2])
        s.commit()
        w1_id, w2_id = str(w1.id), str(w2.id)
        h1 = {"Authorization": f"Bearer {create_token(u1.id)}"}
        h2 = {"Authorization": f"Bearer {create_token(u2.id)}"}

    admin_h = _admin_headers(engine)

    # Worker 1 can read own profile & checkins, NOT Worker 2's
    assert client.get(f"/workers/{w1_id}", headers=h1).status_code == 200
    assert client.get(f"/workers/{w2_id}", headers=h1).status_code == 403
    assert client.get(f"/checkins/worker/{w1_id}", headers=h1).status_code == 200
    assert client.get(f"/checkins/worker/{w2_id}", headers=h1).status_code == 403
    assert client.get(f"/admin/verifications", headers=h2).status_code == 403

    # Admin can read any worker & verification queue
    assert client.get(f"/workers/{w2_id}", headers=admin_h).status_code == 200
    assert client.get(f"/checkins/worker/{w2_id}", headers=admin_h).status_code == 200
    assert client.get(f"/admin/verifications", headers=admin_h).status_code == 200

    # Deletion request & callback work for authenticated worker
    assert client.post("/profile/deletion-request", headers=h1).status_code == 200
    assert client.post("/support/callback", json={"screen": "home"}, headers=h1).status_code == 200


def test_supabase_storage_upload_and_download(monkeypatch, tmp_path):
    from app.services import identity

    stored: dict[str, bytes] = {}

    class FakeBucket:
        def upload(self, *, path, file, file_options=None):
            stored[path] = file

        def download(self, path):
            return stored[path]

    class FakeStorage:
        def from_(self, bucket):
            assert bucket == "gigguard-private"
            return FakeBucket()

    class FakeClient:
        storage = FakeStorage()

    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role-key")
    monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", "gigguard-private")
    monkeypatch.setattr(identity, "PRIVATE_STORAGE_DIR", tmp_path / "local_fallback")
    monkeypatch.setattr(identity, "_get_supabase_client", lambda url, key: FakeClient())

    ref, meta = identity.save_private_data_url("selfies", "user-1", SAMPLE_PNG_DATA_URL)
    assert ref.startswith("selfies/user-1_")
    assert meta["quality_ok"] is True
    assert ref in stored
    assert not (tmp_path / "local_fallback").exists()  # nothing written locally

    downloaded = identity.download_private_file(ref)
    assert downloaded is not None
    raw, media_type = downloaded
    assert raw == stored[ref]
    assert media_type == "image/png"
