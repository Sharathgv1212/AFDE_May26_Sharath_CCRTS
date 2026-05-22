"""
crud.py
-------
Centralized data-access helpers so routes stay thin.

Where business rules touch multiple tables (status transitions, escalation,
audit history), the orchestration lives here.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session, joinedload

from . import models, schemas
from .schemas import ALLOWED_TRANSITIONS
from .sla import compute_due


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_user_by_email(db: Session, email: str) -> models.User | None:
    return db.query(models.User).filter(func.lower(models.User.email) == email.lower()).first()


def list_users(
    db: Session,
    *,
    role: str | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[models.User]:
    q = db.query(models.User)
    if role:
        q = q.filter(models.User.role == role)
    if search:
        like = f"%{search.lower()}%"
        q = q.filter(
            or_(
                func.lower(models.User.name).like(like),
                func.lower(models.User.email).like(like),
            )
        )
    return q.order_by(models.User.id).offset(skip).limit(limit).all()


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

def list_categories(db: Session) -> list[models.Category]:
    return db.query(models.Category).order_by(models.Category.name).all()


def create_category(db: Session, payload: schemas.CategoryCreate) -> models.Category:
    cat = models.Category(name=payload.name.strip(), description=payload.description)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


# ---------------------------------------------------------------------------
# Complaints
# ---------------------------------------------------------------------------

def _next_complaint_code(db: Session) -> str:
    """Generate CCRTS-000001 style identifiers."""
    last = db.query(func.max(models.Complaint.id)).scalar() or 0
    return f"CCRTS-{last + 1:06d}"


def create_complaint(
    db: Session,
    *,
    customer: models.User,
    payload: schemas.ComplaintCreate,
) -> models.Complaint:
    code = _next_complaint_code(db)
    due = compute_due(payload.priority)
    c = models.Complaint(
        complaint_code=code,
        customer_id=customer.id,
        category_id=payload.category_id,
        subject=payload.subject,
        description=payload.description,
        priority=payload.priority,
        status="open",
        sla_due_at=due,
    )
    db.add(c)
    db.flush()  # populate c.id

    db.add(
        models.ComplaintHistory(
            complaint_id=c.id,
            actor_id=customer.id,
            event="created",
            new_value="open",
            note=f"Complaint registered by {customer.name}",
        )
    )
    return c


def get_complaint(db: Session, complaint_id: int) -> models.Complaint | None:
    return (
        db.query(models.Complaint)
        .options(
            joinedload(models.Complaint.customer),
            joinedload(models.Complaint.assigned_agent),
            joinedload(models.Complaint.category),
            joinedload(models.Complaint.history),
            joinedload(models.Complaint.attachments),
            joinedload(models.Complaint.feedback),
        )
        .filter(models.Complaint.id == complaint_id)
        .first()
    )


def get_complaint_by_code(db: Session, code: str) -> models.Complaint | None:
    return (
        db.query(models.Complaint)
        .filter(models.Complaint.complaint_code == code)
        .first()
    )


def assign_agent(
    db: Session,
    *,
    complaint: models.Complaint,
    agent: models.User,
    actor: models.User,
) -> models.Complaint:
    old_agent_id = complaint.assigned_agent_id
    old_status = complaint.status
    complaint.assigned_agent_id = agent.id
    if complaint.status == "open":
        complaint.status = "assigned"

    db.add(
        models.ComplaintHistory(
            complaint_id=complaint.id,
            actor_id=actor.id,
            event="assigned",
            old_value=str(old_agent_id) if old_agent_id else None,
            new_value=str(agent.id),
            note=f"Assigned to {agent.name} ({agent.email})",
        )
    )
    if old_status != complaint.status:
        db.add(
            models.ComplaintHistory(
                complaint_id=complaint.id,
                actor_id=actor.id,
                event="status_change",
                old_value=old_status,
                new_value=complaint.status,
                note="Status auto-advanced on assignment",
            )
        )
    return complaint


def change_status(
    db: Session,
    *,
    complaint: models.Complaint,
    new_status: str,
    actor: models.User,
    note: str | None = None,
) -> models.Complaint:
    old_status = complaint.status
    if new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
        raise ValueError(
            f"Illegal status transition: {old_status} -> {new_status}"
        )

    complaint.status = new_status
    now = _utcnow()
    if new_status == "resolved":
        complaint.resolved_at = now
    if new_status == "closed":
        complaint.closed_at = now
    if new_status == "escalated":
        complaint.escalated_at = now
    if new_status == "in_progress" and old_status == "resolved":
        # Reopen path -- clear resolved timestamp
        complaint.resolved_at = None

    db.add(
        models.ComplaintHistory(
            complaint_id=complaint.id,
            actor_id=actor.id,
            event="status_change" if new_status != "escalated" else "escalated",
            old_value=old_status,
            new_value=new_status,
            note=note,
        )
    )
    return complaint


def add_resolution(
    db: Session,
    *,
    complaint: models.Complaint,
    notes: str,
    actor: models.User,
) -> models.Complaint:
    complaint.resolution_notes = notes
    db.add(
        models.ComplaintHistory(
            complaint_id=complaint.id,
            actor_id=actor.id,
            event="resolution_added",
            note=notes[:200],
        )
    )
    # If still active, flip to resolved
    if complaint.status in {"open", "assigned", "in_progress", "pending_customer", "escalated"}:
        return change_status(
            db, complaint=complaint, new_status="resolved", actor=actor,
            note="Resolution added",
        )
    return complaint


def update_complaint(
    db: Session,
    *,
    complaint: models.Complaint,
    payload: schemas.ComplaintUpdate,
    actor: models.User,
) -> models.Complaint:
    fields = payload.model_dump(exclude_unset=True)
    if "priority" in fields and fields["priority"] != complaint.priority:
        # Recompute SLA when priority changes
        old = complaint.priority
        complaint.priority = fields.pop("priority")
        complaint.sla_due_at = compute_due(complaint.priority, started_at=complaint.created_at)
        db.add(
            models.ComplaintHistory(
                complaint_id=complaint.id,
                actor_id=actor.id,
                event="priority_change",
                old_value=old,
                new_value=complaint.priority,
                note="SLA window recomputed",
            )
        )
    for k, v in fields.items():
        setattr(complaint, k, v)
    return complaint


def list_complaints(
    db: Session,
    *,
    requester: models.User,
    status: str | None = None,
    priority: str | None = None,
    category_id: int | None = None,
    assigned_agent_id: int | None = None,
    customer_id: int | None = None,
    q: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[models.Complaint]:
    """
    Role-aware listing:
      - customers see only their own complaints
      - agents see complaints assigned to them (unless they filter explicitly)
      - supervisors/admins see everything
    """
    query = db.query(models.Complaint)

    if requester.role == "customer":
        query = query.filter(models.Complaint.customer_id == requester.id)
    elif requester.role == "agent" and assigned_agent_id is None and customer_id is None:
        query = query.filter(models.Complaint.assigned_agent_id == requester.id)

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
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(
            or_(
                func.lower(models.Complaint.subject).like(like),
                func.lower(models.Complaint.description).like(like),
                func.lower(models.Complaint.complaint_code).like(like),
            )
        )

    return (
        query.order_by(desc(models.Complaint.created_at))
        .offset(skip)
        .limit(limit)
        .all()
    )


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

def upsert_feedback(
    db: Session,
    *,
    complaint: models.Complaint,
    customer: models.User,
    payload: schemas.FeedbackIn,
) -> models.Feedback:
    if complaint.feedback:
        complaint.feedback.rating = payload.rating
        complaint.feedback.comments = payload.comments
        fb = complaint.feedback
    else:
        fb = models.Feedback(
            complaint_id=complaint.id,
            customer_id=customer.id,
            rating=payload.rating,
            comments=payload.comments,
        )
        db.add(fb)
    db.add(
        models.ComplaintHistory(
            complaint_id=complaint.id,
            actor_id=customer.id,
            event="feedback",
            new_value=str(payload.rating),
            note=(payload.comments or "")[:200],
        )
    )
    return fb


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

def list_notifications_for(
    db: Session,
    *,
    user: models.User,
    unread_only: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> list[models.Notification]:
    q = db.query(models.Notification).filter(models.Notification.user_id == user.id)
    if unread_only:
        q = q.filter(models.Notification.is_read == 0)
    return (
        q.order_by(desc(models.Notification.created_at))
        .offset(skip)
        .limit(limit)
        .all()
    )


def mark_notifications_read(
    db: Session, *, user: models.User, ids: Iterable[int] | None = None
) -> int:
    q = db.query(models.Notification).filter(
        models.Notification.user_id == user.id,
        models.Notification.is_read == 0,
    )
    if ids is not None:
        ids = list(ids)
        if not ids:
            return 0
        q = q.filter(models.Notification.id.in_(ids))
    rows = q.all()
    for r in rows:
        r.is_read = 1
    return len(rows)
