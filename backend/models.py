"""
models.py
---------
SQLAlchemy ORM models for the Customer Complaint & Resolution Tracking System.

Tables:
    users               -- customers, agents, supervisors, admins
    sessions            -- opaque session tokens (simple auth)
    categories          -- complaint categories (Billing, Technical, etc.)
    complaints          -- core complaint records
    complaint_history   -- audit trail of status / assignment changes
    attachments         -- files uploaded against a complaint
    notifications       -- in-app notifications per user
    feedback            -- post-resolution customer rating
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _utcnow() -> datetime:
    """Timezone-aware UTC now (SQLite stores naive but we keep tz on creation)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Users & sessions
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # role: customer | agent | supervisor | admin
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="customer", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    complaints: Mapped[list["Complaint"]] = relationship(
        "Complaint", back_populates="customer", foreign_keys="Complaint.customer_id"
    )


class Session(Base):
    __tablename__ = "sessions"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship("User")


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)


# ---------------------------------------------------------------------------
# Complaints
# ---------------------------------------------------------------------------

class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Public-facing identifier (e.g., CCRTS-000123)
    complaint_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)

    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    assigned_agent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False, index=True)

    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    # priority: low | medium | high | critical
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium", index=True)
    # status: open | assigned | in_progress | pending_customer | escalated | resolved | closed
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="open", index=True)

    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    sla_due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    customer: Mapped["User"] = relationship("User", foreign_keys=[customer_id], back_populates="complaints")
    assigned_agent: Mapped["User | None"] = relationship("User", foreign_keys=[assigned_agent_id])
    category: Mapped["Category"] = relationship("Category")
    history: Mapped[list["ComplaintHistory"]] = relationship(
        "ComplaintHistory", back_populates="complaint", cascade="all, delete-orphan",
        order_by="ComplaintHistory.created_at",
    )
    attachments: Mapped[list["Attachment"]] = relationship(
        "Attachment", back_populates="complaint", cascade="all, delete-orphan",
    )
    feedback: Mapped["Feedback | None"] = relationship(
        "Feedback", back_populates="complaint", uselist=False, cascade="all, delete-orphan",
    )


class ComplaintHistory(Base):
    __tablename__ = "complaint_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    # event: created | status_change | assigned | resolution_added | escalated | reopened | feedback
    event: Mapped[str] = mapped_column(String(40), nullable=False)
    old_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    new_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    complaint: Mapped["Complaint"] = relationship("Complaint", back_populates="history")
    actor: Mapped["User | None"] = relationship("User")


# ---------------------------------------------------------------------------
# Attachments
# ---------------------------------------------------------------------------

class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    complaint: Mapped["Complaint"] = relationship("Complaint", back_populates="attachments")
    uploader: Mapped["User"] = relationship("User")


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    complaint_id: Mapped[int | None] = mapped_column(ForeignKey("complaints.id", ondelete="CASCADE"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    # kind: created | assigned | status_change | resolved | escalated | feedback
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    is_read: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False, index=True)


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..5
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    complaint: Mapped["Complaint"] = relationship("Complaint", back_populates="feedback")

    __table_args__ = (UniqueConstraint("complaint_id", name="uq_feedback_complaint"),)


# ---------------------------------------------------------------------------
# Phase 2 -- Analytics / ETL output tables
#
# These tables are populated by the etl/ package, not by application
# requests. The /analytics/* router reads from them. Treat them as
# truncate-and-load (each ETL run replaces the contents).
# ---------------------------------------------------------------------------

class AnalyticsComplaintFact(Base):
    """Cleaned, normalized complaint records produced by etl/transform.py."""
    __tablename__ = "analytics_complaints_fact"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    customer_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    category: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    channel: Mapped[str | None] = mapped_column(String(40), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sla_due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    sla_hours: Mapped[float] = mapped_column(Float, nullable=False)
    resolution_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    resolution_bucket: Mapped[str] = mapped_column(String(20), index=True, nullable=False)

    assigned_agent_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    assigned_agent_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    satisfaction_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    sla_breach: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


class AnalyticsSLABreachDaily(Base):
    """Per-day rollup of total complaints and SLA breaches."""
    __tablename__ = "analytics_sla_breach_daily"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bucket_date: Mapped[str] = mapped_column(String(10), index=True, nullable=False)  # YYYY-MM-DD
    total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    breaches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AnalyticsCategorySummary(Base):
    """One row per category with rollup stats."""
    __tablename__ = "analytics_category_summary"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resolved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    breaches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_resolution_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)


class AnalyticsResolutionTrend(Base):
    """Monthly average resolution time per priority."""
    __tablename__ = "analytics_resolution_trend"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    month: Mapped[str] = mapped_column(String(7), index=True, nullable=False)  # YYYY-MM
    priority: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    avg_resolution_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    complaints: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AnalyticsAgentPerformance(Base):
    """One row per agent observed in the ETL dataset."""
    __tablename__ = "analytics_agent_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    agent_name: Mapped[str] = mapped_column(String(120), nullable=False)
    assigned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resolved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    breached: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_resolution_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)


class ETLRun(Base):
    """One row per ETL execution."""
    __tablename__ = "etl_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(500), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    rows_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_loaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="success", nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
