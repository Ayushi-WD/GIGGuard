"""Identity verification helpers (Verhoeff Aadhaar checksum) and private file storage.

Never logs Aadhaar numbers, OTP codes, or personal tokens.
"""

import base64
import mimetypes
import os
import re
from datetime import date
from pathlib import Path
from uuid import uuid4

PRIVATE_STORAGE_DIR = Path(
    os.getenv("PRIVATE_STORAGE_DIR")
    or (Path(__file__).resolve().parents[2] / "private_storage")
)

_SUPABASE_CLIENT_CACHE: dict[tuple[str, str], object] = {}


def _supabase_config() -> tuple[str, str, str] | None:
    url = (os.getenv("SUPABASE_URL") or "").strip()
    if not url:
        return None
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not key:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY must be set when SUPABASE_URL is configured")
    bucket = (os.getenv("SUPABASE_STORAGE_BUCKET") or "gigguard-private").strip() or "gigguard-private"
    return url, key, bucket


def _get_supabase_client(url: str, key: str):
    cache_key = (url, key)
    client = _SUPABASE_CLIENT_CACHE.get(cache_key)
    if client is None:
        from supabase import create_client

        client = create_client(url, key)
        _SUPABASE_CLIENT_CACHE[cache_key] = client
    return client


def _content_type_for_ext(ext: str) -> str:
    guessed, _ = mimetypes.guess_type(f"file.{ext}")
    return guessed or "application/octet-stream"

# Verhoeff multiplication, permutation, and inverse tables
_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)


def is_valid_aadhaar_verhoeff(raw: str) -> bool:
    """Return True if raw is a 12-digit Aadhaar passing the Verhoeff checksum.

    Aadhaar numbers also never start with 0 or 1.
    """
    digits = re.sub(r"\s+", "", raw or "")
    if len(digits) != 12 or not digits.isdigit():
        return False
    if digits[0] in ("0", "1"):
        return False
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def calculate_age_years(dob_str: str, today: date | None = None) -> int:
    """Parse YYYY-MM-DD and return age in full years."""
    born = date.fromisoformat(dob_str.strip())
    ref = today or date.today()
    return ref.year - born.year - ((ref.month, ref.day) < (born.month, born.day))


def save_private_data_url(category: str, owner_id: str, data_url: str) -> tuple[str, dict]:
    """Decode a base64 data URL (or raw base64 image) and store it in private storage.

    Uses Supabase Storage when SUPABASE_URL is set, otherwise local PRIVATE_STORAGE_DIR.
    Returns (relative_ref, quality_info). Never stores files in git.
    """
    if not data_url or not data_url.strip():
        raise ValueError("Image data is empty")

    ext = "png"
    b64_payload = data_url.strip()
    if b64_payload.startswith("data:"):
        header, _, body = b64_payload.partition(",")
        if not body:
            raise ValueError("Invalid data URL")
        if "jpeg" in header or "jpg" in header:
            ext = "jpg"
        elif "webp" in header:
            ext = "webp"
        b64_payload = body

    try:
        raw_bytes = base64.b64decode(b64_payload, validate=True)
    except Exception as exc:
        raise ValueError("Could not decode uploaded image") from exc

    return save_private_bytes(category, owner_id, raw_bytes, ext=ext)


def save_private_bytes(category: str, owner_id: str, raw_bytes: bytes, ext: str = "jpg") -> tuple[str, dict]:
    """Save raw uploaded bytes into Supabase Storage (when configured) or local fallback."""
    if len(raw_bytes) < 32:
        raise ValueError("Image looks too small or blank. Please try again.")
    safe_ext = re.sub(r"[^a-zA-Z0-9]", "", ext or "jpg")[:6] or "jpg"
    filename = f"{owner_id}_{uuid4().hex[:12]}.{safe_ext}"
    rel_ref = f"{category}/{filename}"

    cfg = _supabase_config()
    if cfg is not None:
        url, key, bucket = cfg
        client = _get_supabase_client(url, key)
        client.storage.from_(bucket).upload(
            path=rel_ref,
            file=raw_bytes,
            file_options={
                "content-type": _content_type_for_ext(safe_ext),
                "upsert": "true",
            },
        )
    else:
        target_dir = PRIVATE_STORAGE_DIR / category
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / filename).write_bytes(raw_bytes)

    return rel_ref, {"bytes": len(raw_bytes), "quality_ok": True}


def resolve_private_file(rel_ref: str) -> Path | None:
    """Safely resolve a stored relative reference inside PRIVATE_STORAGE_DIR."""
    if not rel_ref or ".." in rel_ref:
        return None
    candidate = (PRIVATE_STORAGE_DIR / rel_ref).resolve()
    root = PRIVATE_STORAGE_DIR.resolve()
    if root not in candidate.parents or not candidate.is_file():
        return None
    return candidate


def download_private_file(rel_ref: str) -> tuple[bytes, str] | None:
    """Download a private file from Supabase Storage (when configured) or local fallback."""
    if not rel_ref or ".." in rel_ref:
        return None
    ext = rel_ref.rsplit(".", 1)[-1] if "." in rel_ref else "bin"
    media_type = _content_type_for_ext(ext)

    cfg = _supabase_config()
    if cfg is not None:
        url, key, bucket = cfg
        client = _get_supabase_client(url, key)
        try:
            data = client.storage.from_(bucket).download(rel_ref)
        except Exception:
            return None
        if not data:
            return None
        return bytes(data), media_type

    resolved = resolve_private_file(rel_ref)
    if resolved is None:
        return None
    return resolved.read_bytes(), media_type
