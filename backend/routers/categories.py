"""
/categories endpoints.

Anyone authenticated can list categories (needed by the complaint form);
admins can create new ones.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..db import get_db
from ..security import get_current_user, require_roles

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[schemas.CategoryOut])
def list_categories(
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    return crud.list_categories(db)


@router.post("", response_model=schemas.CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: schemas.CategoryCreate,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("admin")),
):
    existing = (
        db.query(models.Category)
        .filter(models.Category.name == payload.name.strip())
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Category already exists")
    return crud.create_category(db, payload)
