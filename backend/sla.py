"""
sla.py
------
SLA computation + escalation engine.

Priority -> resolution window (per the problem statement):
    low      -> 72 hours
    medium   -> 48 hours
    high     -> 24 hours
    critical -> 4 hours
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from . import models

SLA_HOURS: dict[str, int] = {
    "low": 72,
    "medium": 48,
    "high": 24,
    "critical": 4,
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def compute_due(priority: str, started_at: datetime | None = None) -> datetime:
    """Return the SLA due timestamp for a complaint of given priority."""
    hours = SLA_HOURS.get(priority, SLA_HOURS["medium"])
    base = started_at or _utcnow()
    return base + timedelta(hours=hours)


def is_breached(complaint: models.Complaint, *, now: datetime | None = None) -> bool:
    """A complaint is breaching SLA if it's past due and not yet resolved/closed."""
    if complaint.status in {"resolved", "closed"}:
        return False
    return (now or _utcnow()) > complaint.sla_due_at


def escalate_overdue(db: Session) -> list[models.Complaint]:
    """
    Find every complaint that is past its SLA window AND not already
    resolved/closed/escalated, flip its status to 'escalated', and write
    a history entry.  Returns the list of newly escalated complaints.

    Callers are responsible for committing the session and emitting
    notifications.
    """
    now = _utcnow()
    rows = (
        db.query(models.Complaint)
        .filter(
            models.Complaint.sla_due_at < now,
            models.Complaint.status.notin_(["resolved", "closed", "escalated"]),
        )
        .all()
    )
    newly_escalated: list[models.Complaint] = []
    for c in rows:
        old_status = c.status
        c.status = "escalated"
        c.escalated_at = now
        db.add(
            models.ComplaintHistory(
                complaint_id=c.id,
                actor_id=None,
                event="escalated",
                old_value=old_status,
                new_value="escalated",
                note="Auto-escalated: SLA breached.",
            )
        )
        newly_escalated.append(c)
    return newly_escalated
