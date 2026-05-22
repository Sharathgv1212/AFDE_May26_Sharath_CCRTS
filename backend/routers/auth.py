"""
/auth and /users endpoints.

Auth flow:
    POST /auth/register   -> create user (default role: customer)
    POST /auth/login      -> verify password, issue session token
    POST /auth/logout     -> revoke current session token
    GET  /auth/me         -> current user

Admin-only:
    GET  /users           -> list users (filter by role / search)
    POST /users           -> create user with any role
    GET  /users/{id}      -> get one
    PATCH /users/{id}     -> update name/phone/role
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..db import get_db
from ..security import (
    _extract_bearer,
    get_current_user,
    hash_password,
    issue_session,
    require_roles,
    revoke_session,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/users", tags=["users"])


# ---------------------------------------------------------------------------
# /auth
# ---------------------------------------------------------------------------

@router.post("/register", response_model=schemas.LoginOut, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    """Public registration. Anyone signing up here gets the 'customer' role,
    regardless of what they send in the body (admins create privileged users)."""
    if crud.get_user_by_email(db, payload.email):
        raise HTTPException(status_code=409, detail="Email already registered")
    user = models.User(
        name=payload.name,
        email=payload.email.lower(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role="customer",  # force customer on public signup
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = issue_session(db, user)
    return schemas.LoginOut(token=token, user=schemas.UserOut.model_validate(user))


@router.post("/login", response_model=schemas.LoginOut)
def login(payload: schemas.LoginIn, db: Session = Depends(get_db)):
    user = crud.get_user_by_email(db, payload.email)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = issue_session(db, user)
    return schemas.LoginOut(token=token, user=schemas.UserOut.model_validate(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    """Revoke the current session token."""
    token = _extract_bearer(authorization)
    if token:
        revoke_session(db, token)
    return None


@router.get("/me", response_model=schemas.UserOut)
def me(current: models.User = Depends(get_current_user)):
    return current


# ---------------------------------------------------------------------------
# /users  (admin-only management)
# ---------------------------------------------------------------------------

@users_router.get("", response_model=list[schemas.UserOut])
def list_users(
    role: str | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("admin", "supervisor")),
):
    return crud.list_users(db, role=role, search=search, skip=skip, limit=limit)


@users_router.post("", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: schemas.UserCreate,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("admin")),
):
    if crud.get_user_by_email(db, payload.email):
        raise HTTPException(status_code=409, detail="Email already registered")
    user = models.User(
        name=payload.name,
        email=payload.email.lower(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@users_router.get("/{user_id}", response_model=schemas.UserOut)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("admin", "supervisor")),
):
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@users_router.patch("/{user_id}", response_model=schemas.UserOut)
def update_user(
    user_id: int,
    payload: schemas.UserUpdate,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("admin")),
):
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(user, k, v)
    db.commit()
    db.refresh(user)
    return user
