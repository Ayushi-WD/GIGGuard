"""Auth dependencies: who is calling, and are they allowed?

Supports both Supabase JWT tokens (frontend auth) and legacy GIG-Guard tokens.
Controlled by the AUTH_ENFORCED environment variable (default: off).
"""

import os
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.auth_utils import decode_token, verify_supabase_jwt
from app.database import get_db
from app.models import User, UserRole


def auth_enforced() -> bool:
    return os.getenv("AUTH_ENFORCED", "false").strip().lower() in ("1", "true", "yes")


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    user = None
    supabase_user_id = None

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

        # Try Supabase JWT first
        supabase_payload = verify_supabase_jwt(token)
        if supabase_payload:
            supabase_user_id = supabase_payload.get("sub")
            if supabase_user_id:
                user = db.get(User, UUID(supabase_user_id))
                # If local user doesn't exist yet, create a stub linked to Supabase
                if user is None:
                    user = User(
                        id=UUID(supabase_user_id),
                        username=supabase_user_id,
                        email=supabase_payload.get("email"),
                        full_name=supabase_payload.get("full_name"),
                        role=UserRole.WORKER,
                        password_hash="supabase_auth",
                    )
                    db.add(user)
                    try:
                        db.commit()
                    except IntegrityError:
                        db.rollback()
                        user = db.get(User, UUID(supabase_user_id))
                        if user is None:
                            raise HTTPException(status_code=409, detail="Account provisioning conflict. Contact support.")
                    db.refresh(user)
        else:
            # Fall back to legacy GIG-Guard token
            user_id = decode_token(token)
            if user_id:
                try:
                    user = db.get(User, UUID(user_id))
                except ValueError:
                    user = None

    if user is None and auth_enforced():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_admin(user: User | None = Depends(get_current_user)) -> User | None:
    if not auth_enforced():
        return user
    if user is None or user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user


def ensure_self_or_admin(user: User | None, worker_id: UUID) -> None:
    """Raise 403 unless the caller is an admin or owns this worker profile."""
    if not auth_enforced():
        return
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing or invalid token")
    if user.role == UserRole.ADMIN or user.worker_id == worker_id:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own data")


def require_self_or_admin(worker_id: UUID, user: User | None = Depends(get_current_user)) -> User | None:
    """For routes with a {worker_id} path parameter."""
    ensure_self_or_admin(user, worker_id)
    return user
