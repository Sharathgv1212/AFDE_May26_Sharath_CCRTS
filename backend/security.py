"""
security.py
-----------
Password hashing + session token issuance + FastAPI auth dependencies.

Auth model is intentionally lightweight (per scope decision):
    - Passwords are hashed with bcrypt.
    - On login, the server issues an opaque UUID token stored in `sessions`.
    - Clients send the token via the `Authorization: Bearer <token>` header.
    - Role-based access is enforced via `require_roles(...)` dependencies.
"""
from __future__ import annotations

import secrets

import bcrypt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from .db import get_db
from .models import Session as SessionModel
from .models import User


# ---------------------------------------------------------------------------
# Passwords
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    """bcrypt-hash a plaintext password, returning a UTF-8 string."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Constant-time password verification."""
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

def issue_session(db: Session, user: User) -> str:
    """Generate a new opaque token for `user`, persist it, and return it."""
    token = secrets.token_urlsafe(32)
    db.add(SessionModel(token=token, user_id=user.id))
    db.commit()
    return token


def revoke_session(db: Session, token: str) -> None:
    """Best-effort revocation (no error if the token doesn't exist)."""
    sess = db.get(SessionModel, token)
    if sess:
        db.delete(sess)
        db.commit()


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------

def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    # Allow raw token too (handy for quick curl tests)
    if len(parts) == 1:
        return parts[0]
    return None


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header",
        )
    sess = db.get(SessionModel, token)
    if not sess:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session"
        )
    user = db.get(User, sess.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session user no longer exists"
        )
    return user


def require_roles(*roles: str):
    """Dependency factory: ensures current user has one of the given roles."""
    allowed = set(roles)

    def _checker(current: User = Depends(get_current_user)) -> User:
        if current.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {sorted(allowed)}",
            )
        return current

    return _checker
