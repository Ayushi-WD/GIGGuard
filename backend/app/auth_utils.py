"""Authentication, password hashing and signed token utilities.

Supports both legacy GIG-Guard tokens and Supabase JWT verification.
"""

import hashlib
import hmac
import os
import secrets
import time

try:
    import jwt  # PyJWT
except ImportError:  # pragma: no cover
    jwt = None

TOKEN_TTL_SECONDS = 24 * 60 * 60  # tokens last 24 hours
DEV_AUTH_SECRET = "dev-only-secret-change-me"


def hash_password(password: str) -> str:
    """Generate a secure PBKDF2 HMAC SHA-256 hash with random 16-byte salt."""
    salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${key.hex()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify that a plain password matches the hashed string."""
    try:
        salt, key_hex = hashed_password.split("$", 1)
        key = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return secrets.compare_digest(key.hex(), key_hex)
    except Exception:
        return False


def _secret() -> bytes:
    """Signing key from AUTH_SECRET. Falls back to a dev value for local runs and tests."""
    return os.getenv("AUTH_SECRET", DEV_AUTH_SECRET).encode("utf-8")


def _sign(message: str) -> str:
    return hmac.new(_secret(), message.encode("utf-8"), hashlib.sha256).hexdigest()


def create_token(user_id, now: float | None = None) -> str:
    """Return a signed token: '<user_id>.<expiry>.<signature>'."""
    expires = int((now if now is not None else time.time()) + TOKEN_TTL_SECONDS)
    message = f"{user_id}.{expires}"
    return f"{message}.{_sign(message)}"


def decode_token(token: str, now: float | None = None) -> str | None:
    """Return the user id if the token is genuine and not expired, else None."""
    try:
        user_id, expires, signature = token.split(".")
        if not hmac.compare_digest(_sign(f"{user_id}.{expires}"), signature):
            return None
        if int(expires) < (now if now is not None else time.time()):
            return None
        return user_id
    except Exception:
        return None


def verify_supabase_jwt(token: str) -> dict | None:
    """Validate against the configured project's Auth API (HS256 and asymmetric keys).

    Never trust unverified JWT claims or client-editable role metadata.
    """
    import httpx
    from uuid import UUID
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = os.getenv("SUPABASE_ANON_KEY", "").strip()
    if not url or not key or jwt is None:
        return None
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") not in ("HS256", "ES256", "RS256"):
            return None
        response = httpx.get(
            f"{url}/auth/v1/user",
            headers={"apikey": key, "Authorization": f"Bearer {token}"},
            timeout=8.0,
        )
        if response.status_code != 200:
            return None
        data = response.json()
        if data.get("role") != "authenticated" or not data.get("email_confirmed_at"):
            return None
        subject = str(UUID(data["id"]))
        metadata = data.get("user_metadata") or {}
        return {"sub": subject, "email": data.get("email"),
                "full_name": str(metadata.get("full_name") or "")[:150] or None}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, jwt.PyJWTError):
        return None
