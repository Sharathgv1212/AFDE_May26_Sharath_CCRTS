"""
/dashboard endpoints -- aggregate stats + agent performance reports.

Customers see stats scoped to their own complaints; staff see global stats.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..security import get_current_user, require_roles
from ..sla import is_breached

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _scope(db: Session, user: models.User):
    q = db.query(models.Complaint)
    if user.role == "customer":
        q = q.filter(models.Complaint.customer_id == user.id)
    elif user.role == "agent":
        q = q.filter(models.Complaint.assigned_agent_id == user.id)
    return q


@router.get("/stats", response_model=schemas.DashboardStats)
def dashboard_stats(
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    base = _scope(db, current).subquery()

    def count_where(predicate) -> int:
        q = _scope(db, current).filter(predicate)
        return q.count()

    total = _scope(db, current).count()
    by_status = {
        s: count_where(models.Complaint.status == s)
        for s in [
            "open", "assigned", "in_progress", "pending_customer",
            "escalated", "resolved", "closed",
        ]
    }
    by_priority = {
        p: count_where(models.Complaint.priority == p)
        for p in ["low", "medium", "high", "critical"]
    }

    # By category
    cat_rows = (
        db.query(models.Category.name, func.count(models.Complaint.id))
        .join(models.Complaint, models.Complaint.category_id == models.Category.id)
        .filter(models.Complaint.id.in_(db.query(base.c.id)))
        .group_by(models.Category.name)
        .all()
    )
    by_category = {name: cnt for name, cnt in cat_rows}

    # SLA breaches (active complaints past due)
    now = _utcnow()
    sla_breaches = _scope(db, current).filter(
        models.Complaint.sla_due_at < now,
        models.Complaint.status.notin_(["resolved", "closed"]),
    ).count()

    # Avg resolution time (hours) over resolved+closed
    avg_hours = None
    resolved_rows = _scope(db, current).filter(
        models.Complaint.resolved_at.isnot(None)
    ).all()
    if resolved_rows:
        diffs = [
            (c.resolved_at - c.created_at).total_seconds() / 3600.0
            for c in resolved_rows
        ]
        if diffs:
            avg_hours = round(sum(diffs) / len(diffs), 2)

    # Recent (last 5)
    recent = (
        _scope(db, current)
        .order_by(models.Complaint.created_at.desc())
        .limit(5)
        .all()
    )

    return schemas.DashboardStats(
        total_complaints=total,
        open_complaints=by_status.get("open", 0),
        in_progress_complaints=by_status.get("in_progress", 0),
        resolved_complaints=by_status.get("resolved", 0),
        closed_complaints=by_status.get("closed", 0),
        escalated_complaints=by_status.get("escalated", 0),
        sla_breaches=sla_breaches,
        avg_resolution_hours=avg_hours,
        by_priority=by_priority,
        by_category=by_category,
        by_status=by_status,
        recent_complaints=[schemas.ComplaintOut.model_validate(c) for c in recent],
    )


@router.get("/agents", response_model=list[schemas.AgentPerformanceRow])
def agent_performance(
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("supervisor", "admin")),
):
    agents = db.query(models.User).filter(models.User.role == "agent").all()
    rows: list[schemas.AgentPerformanceRow] = []
    for a in agents:
        assigned = (
            db.query(models.Complaint)
            .filter(models.Complaint.assigned_agent_id == a.id)
            .count()
        )
        resolved_qs = (
            db.query(models.Complaint)
            .filter(
                models.Complaint.assigned_agent_id == a.id,
                models.Complaint.resolved_at.isnot(None),
            )
        )
        resolved_list = resolved_qs.all()
        avg_hours = None
        if resolved_list:
            diffs = [
                (c.resolved_at - c.created_at).total_seconds() / 3600.0
                for c in resolved_list
            ]
            if diffs:
                avg_hours = round(sum(diffs) / len(diffs), 2)
        rows.append(
            schemas.AgentPerformanceRow(
                agent_id=a.id,
                agent_name=a.name,
                assigned=assigned,
                resolved=len(resolved_list),
                avg_resolution_hours=avg_hours,
            )
        )
    rows.sort(key=lambda r: r.resolved, reverse=True)
    return rows
