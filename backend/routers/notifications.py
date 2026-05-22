"""
/notifications endpoints -- read your own in-app notifications and mark them
as read. Notifications are produced by complaint operations (see complaints.py).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..db import get_db
from ..security import get_current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


class _MarkReadIn(BaseModel):
    ids: list[int] | None = None  # None = mark all as read


@router.get("", response_model=list[schemas.NotificationOut])
def list_notifications(
    unread_only: bool = Query(default=False),
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    return crud.list_notifications_for(
        db, user=current, unread_only=unread_only, skip=skip, limit=limit
    )


@router.post("/mark-read")
def mark_read(
    payload: _MarkReadIn,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    updated = crud.mark_notifications_read(db, user=current, ids=payload.ids)
    db.commit()
    return {"updated": updated}


@router.get("/unread-count")
def unread_count(
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    n = (
        db.query(models.Notification)
        .filter(
            models.Notification.user_id == current.id,
            models.Notification.is_read == 0,
        )
        .count()
    )
    return {"unread": n}
