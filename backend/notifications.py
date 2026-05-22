"""
notifications.py
----------------
Helpers to emit in-app notifications *and* append a fake-email log line.

We don't actually send SMTP mail (would require credentials and slow the
demo down).  Instead, every "email" lands in backend/logs/emails.log so
it's clearly visible end-to-end.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from . import models

BACKEND_DIR = Path(__file__).resolve().parent
LOG_DIR = BACKEND_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
EMAIL_LOG = LOG_DIR / "emails.log"


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _log_email(recipient_email: str, subject: str, body: str) -> None:
    """Append a single entry to backend/logs/emails.log."""
    line = (
        f"[{_utcnow_iso()}] TO={recipient_email}\n"
        f"  SUBJECT: {subject}\n"
        f"  BODY:    {body}\n"
        f"{'-' * 72}\n"
    )
    try:
        with EMAIL_LOG.open("a", encoding="utf-8") as fh:
            fh.write(line)
    except OSError:
        # Logging must never break a request
        pass


def notify(
    db: Session,
    *,
    user: models.User,
    title: str,
    message: str,
    kind: str,
    complaint_id: int | None = None,
) -> models.Notification:
    """Create an in-app notification AND append an email-log entry."""
    n = models.Notification(
        user_id=user.id,
        complaint_id=complaint_id,
        title=title,
        message=message,
        kind=kind,
    )
    db.add(n)
    _log_email(user.email, title, message)
    return n
