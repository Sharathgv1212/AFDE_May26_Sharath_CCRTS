"""
/search -- top-level cross-cutting search over complaints.

Accepts the same filters as /complaints plus an explicit `q` term, and
honours the same role-based scoping (customers can't see other people's data).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..security import get_current_user

router = APIRouter(prefix="/search", tags=["search"])


@router.get("/complaints", response_model=list[schemas.ComplaintOut])
def search_complaints(
    q: Optional[str] = Query(default=None, description="Free-text search on subject, description, complaint_code"),
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category_id: Optional[int] = None,
    assigned_agent_id: Optional[int] = None,
    customer_id: Optional[int] = None,
    created_from: Optional[datetime] = Query(default=None, description="ISO8601 inclusive lower bound"),
    created_to: Optional[datetime] = Query(default=None, description="ISO8601 inclusive upper bound"),
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    query = db.query(models.Complaint)

    # Role-based scoping
    if current.role == "customer":
        query = query.filter(models.Complaint.customer_id == current.id)
    elif current.role == "agent" and assigned_agent_id is None and customer_id is None:
        query = query.filter(models.Complaint.assigned_agent_id == current.id)

    if q:
        like = f"%{q.lower()}%"
        query = query.filter(
            or_(
                func.lower(models.Complaint.subject).like(like),
                func.lower(models.Complaint.description).like(like),
                func.lower(models.Complaint.complaint_code).like(like),
            )
        )
    if status:
        query = query.filter(models.Complaint.status == status)
    if priority:
        query = query.filter(models.Complaint.priority == priority)
    if category_id:
        query = query.filter(models.Complaint.category_id == category_id)
    if assigned_agent_id:
        query = query.filter(models.Complaint.assigned_agent_id == assigned_agent_id)
    if customer_id:
        query = query.filter(models.Complaint.customer_id == customer_id)
    if created_from:
        query = query.filter(models.Complaint.created_at >= created_from)
    if created_to:
        query = query.filter(models.Complaint.created_at <= created_to)

    return (
        query.order_by(models.Complaint.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
