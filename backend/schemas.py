"""
schemas.py
----------
Pydantic v2 request/response schemas.

We separate Create / Update / Out models so we never accidentally
expose password hashes or accept fields the client shouldn't set.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# ---------------------------------------------------------------------------
# Enums (kept as Literals for tighter validation messages)
# ---------------------------------------------------------------------------

Role = Literal["customer", "agent", "supervisor", "admin"]
Priority = Literal["low", "medium", "high", "critical"]
Status = Literal[
    "open",
    "assigned",
    "in_progress",
    "pending_customer",
    "escalated",
    "resolved",
    "closed",
]

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "open": {"assigned", "in_progress", "escalated", "closed"},
    "assigned": {"in_progress", "pending_customer", "escalated", "resolved"},
    "in_progress": {"pending_customer", "escalated", "resolved"},
    "pending_customer": {"in_progress", "resolved", "escalated"},
    "escalated": {"in_progress", "resolved"},
    "resolved": {"closed", "in_progress"},  # reopen path
    "closed": set(),
}


# ---------------------------------------------------------------------------
# Users / auth
# ---------------------------------------------------------------------------

class UserCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=40)
    password: str = Field(..., min_length=6, max_length=128)
    role: Role = "customer"


class UserUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=40)
    role: Optional[Role] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    phone: Optional[str] = None
    role: Role
    created_at: datetime


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class LoginOut(BaseModel):
    token: str
    user: UserOut


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=255)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: Optional[str] = None


# ---------------------------------------------------------------------------
# Complaints
# ---------------------------------------------------------------------------

class ComplaintCreate(BaseModel):
    subject: str = Field(..., min_length=4, max_length=200)
    description: str = Field(..., min_length=10)
    category_id: int = Field(..., gt=0)
    priority: Priority = "medium"


class ComplaintUpdate(BaseModel):
    """Generic update — agents/supervisors/admins can change these."""
    subject: Optional[str] = Field(default=None, min_length=4, max_length=200)
    description: Optional[str] = Field(default=None, min_length=10)
    category_id: Optional[int] = Field(default=None, gt=0)
    priority: Optional[Priority] = None
    assigned_agent_id: Optional[int] = Field(default=None, gt=0)
    resolution_notes: Optional[str] = None


class StatusChangeIn(BaseModel):
    status: Status
    note: Optional[str] = None

    @field_validator("status")
    @classmethod
    def _not_open(cls, v: str) -> str:
        # 'open' is only set at creation
        if v == "open":
            raise ValueError("Cannot transition back to 'open'")
        return v


class AssignIn(BaseModel):
    agent_id: int = Field(..., gt=0)


class ResolveIn(BaseModel):
    resolution_notes: str = Field(..., min_length=4)


class ComplaintHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    note: Optional[str] = None
    actor_id: Optional[int] = None
    created_at: datetime


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    complaint_id: int
    file_name: str
    content_type: Optional[str] = None
    size_bytes: int
    uploader_id: int
    created_at: datetime


class FeedbackIn(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comments: Optional[str] = None


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    complaint_id: int
    customer_id: int
    rating: int
    comments: Optional[str] = None
    created_at: datetime


class ComplaintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    complaint_code: str
    subject: str
    description: str
    priority: Priority
    status: Status
    customer_id: int
    assigned_agent_id: Optional[int] = None
    category_id: int
    resolution_notes: Optional[str] = None
    sla_due_at: datetime
    escalated_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ComplaintDetail(ComplaintOut):
    """Full detail including related rows for the detail page."""
    customer: Optional[UserOut] = None
    assigned_agent: Optional[UserOut] = None
    category: Optional[CategoryOut] = None
    history: list[ComplaintHistoryOut] = []
    attachments: list[AttachmentOut] = []
    feedback: Optional[FeedbackOut] = None


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    complaint_id: Optional[int] = None
    title: str
    message: str
    kind: str
    is_read: int
    created_at: datetime


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardStats(BaseModel):
    total_complaints: int
    open_complaints: int
    in_progress_complaints: int
    resolved_complaints: int
    closed_complaints: int
    escalated_complaints: int
    sla_breaches: int
    avg_resolution_hours: Optional[float] = None
    by_priority: dict[str, int]
    by_category: dict[str, int]
    by_status: dict[str, int]
    recent_complaints: list[ComplaintOut] = []


class AgentPerformanceRow(BaseModel):
    agent_id: int
    agent_name: str
    assigned: int
    resolved: int
    avg_resolution_hours: Optional[float] = None


class SLACheckResult(BaseModel):
    checked: int
    newly_escalated: int
    escalated_codes: list[str] = []


# ---------------------------------------------------------------------------
# Phase 2 -- Analytics / ETL
# ---------------------------------------------------------------------------

class ETLRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    rows_extracted: int
    rows_loaded: int
    status: str
    message: Optional[str] = None


class AnalyticsSummary(BaseModel):
    """Headline KPIs for the analytics page."""
    fact_rows: int
    sla_breaches: int
    breach_rate_pct: float
    avg_resolution_hours: Optional[float] = None
    avg_satisfaction: Optional[float] = None
    categories: int
    last_run: Optional[ETLRunOut] = None


class SLABreachDailyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    bucket_date: str
    total: int
    breaches: int


class CategorySummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    category: str
    total: int
    resolved: int
    breaches: int
    avg_resolution_hours: Optional[float] = None
    avg_rating: Optional[float] = None


class ResolutionTrendOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    month: str
    priority: str
    avg_resolution_hours: Optional[float] = None
    complaints: int


class AgentPerformanceAnalyticsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    agent_id: Optional[int] = None
    agent_name: str
    assigned: int
    resolved: int
    breached: int
    avg_resolution_hours: Optional[float] = None
    avg_rating: Optional[float] = None


class ETLRefreshResult(BaseModel):
    rows_loaded: int
    started_at: datetime
    finished_at: datetime
    etl_run_id: int
    source: str
