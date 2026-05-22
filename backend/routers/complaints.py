"""
/complaints endpoints -- registration, workflow, assignment, resolution,
attachments, history, feedback, SLA check, and listing/search.
"""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..db import get_db
from ..notifications import notify
from ..security import get_current_user, require_roles
from ..sla import escalate_overdue, is_breached

router = APIRouter(prefix="/complaints", tags=["complaints"])

BACKEND_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".txt", ".log", ".csv", ".doc", ".docx"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ensure_can_view(complaint: models.Complaint, user: models.User) -> None:
    """Customers may only view their own complaints; agents see assigned ones;
    supervisors and admins see everything."""
    if user.role in {"admin", "supervisor"}:
        return
    if user.role == "agent":
        # Agent can view if assigned, OR if not yet assigned (queue view)
        if complaint.assigned_agent_id in {None, user.id}:
            return
        raise HTTPException(status_code=403, detail="Not assigned to this complaint")
    if user.role == "customer" and complaint.customer_id == user.id:
        return
    raise HTTPException(status_code=403, detail="Not authorized to view this complaint")


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

@router.post("", response_model=schemas.ComplaintOut, status_code=status.HTTP_201_CREATED)
def register_complaint(
    payload: schemas.ComplaintCreate,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    """Customers register complaints. Admins/supervisors may also create them
    on behalf of an unknown customer using their own account."""
    category = db.get(models.Category, payload.category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    complaint = crud.create_complaint(db, customer=current, payload=payload)

    # Notifications: confirmation to the customer + alert to all supervisors
    notify(
        db,
        user=current,
        title=f"Complaint {complaint.complaint_code} registered",
        message=f"We've received your complaint '{complaint.subject}'. We'll be in touch shortly.",
        kind="created",
        complaint_id=complaint.id,
    )
    supervisors = db.query(models.User).filter(models.User.role == "supervisor").all()
    for sup in supervisors:
        notify(
            db,
            user=sup,
            title=f"New complaint queued: {complaint.complaint_code}",
            message=f"{complaint.subject} (priority={complaint.priority})",
            kind="created",
            complaint_id=complaint.id,
        )
    db.commit()
    db.refresh(complaint)
    return complaint


# ---------------------------------------------------------------------------
# List & get
# ---------------------------------------------------------------------------

@router.get("", response_model=list[schemas.ComplaintOut])
def list_complaints(
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    category_id: int | None = Query(default=None),
    assigned_agent_id: int | None = Query(default=None),
    customer_id: int | None = Query(default=None),
    q: str | None = Query(default=None, description="Search subject/description/code"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    return crud.list_complaints(
        db,
        requester=current,
        status=status,
        priority=priority,
        category_id=category_id,
        assigned_agent_id=assigned_agent_id,
        customer_id=customer_id,
        q=q,
        skip=skip,
        limit=limit,
    )


@router.get("/{complaint_id}", response_model=schemas.ComplaintDetail)
def get_complaint(
    complaint_id: int,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    complaint = crud.get_complaint(db, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    _ensure_can_view(complaint, current)
    return complaint


@router.get("/code/{code}", response_model=schemas.ComplaintDetail)
def get_complaint_by_code(
    code: str,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    complaint = crud.get_complaint_by_code(db, code)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    _ensure_can_view(complaint, current)
    return complaint


# ---------------------------------------------------------------------------
# Update / status / assign / resolve
# ---------------------------------------------------------------------------

@router.patch("/{complaint_id}", response_model=schemas.ComplaintOut)
def update_complaint(
    complaint_id: int,
    payload: schemas.ComplaintUpdate,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("agent", "supervisor", "admin")),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    crud.update_complaint(db, complaint=complaint, payload=payload, actor=current)
    db.commit()
    db.refresh(complaint)
    return complaint


@router.post("/{complaint_id}/assign", response_model=schemas.ComplaintOut)
def assign(
    complaint_id: int,
    payload: schemas.AssignIn,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("supervisor", "admin")),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    agent = db.get(models.User, payload.agent_id)
    if not agent or agent.role != "agent":
        raise HTTPException(status_code=400, detail="agent_id must reference a user with role='agent'")
    crud.assign_agent(db, complaint=complaint, agent=agent, actor=current)
    notify(
        db, user=agent,
        title=f"You've been assigned {complaint.complaint_code}",
        message=f"Subject: {complaint.subject} (priority={complaint.priority})",
        kind="assigned",
        complaint_id=complaint.id,
    )
    # Also tell the customer
    notify(
        db, user=complaint.customer,
        title=f"{complaint.complaint_code} assigned to an agent",
        message=f"Your complaint is now being handled by {agent.name}.",
        kind="assigned",
        complaint_id=complaint.id,
    )
    db.commit()
    db.refresh(complaint)
    return complaint


@router.post("/{complaint_id}/status", response_model=schemas.ComplaintOut)
def change_status(
    complaint_id: int,
    payload: schemas.StatusChangeIn,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("agent", "supervisor", "admin")),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    try:
        crud.change_status(
            db, complaint=complaint, new_status=payload.status,
            actor=current, note=payload.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    notify(
        db, user=complaint.customer,
        title=f"{complaint.complaint_code}: status -> {payload.status}",
        message=payload.note or f"Status updated to {payload.status}.",
        kind="status_change",
        complaint_id=complaint.id,
    )
    db.commit()
    db.refresh(complaint)
    return complaint


@router.post("/{complaint_id}/resolve", response_model=schemas.ComplaintOut)
def resolve(
    complaint_id: int,
    payload: schemas.ResolveIn,
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("agent", "supervisor", "admin")),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if complaint.status == "closed":
        raise HTTPException(status_code=400, detail="Cannot resolve a closed complaint")
    crud.add_resolution(db, complaint=complaint, notes=payload.resolution_notes, actor=current)
    notify(
        db, user=complaint.customer,
        title=f"{complaint.complaint_code} resolved",
        message="Please confirm the resolution and share your feedback.",
        kind="resolved",
        complaint_id=complaint.id,
    )
    db.commit()
    db.refresh(complaint)
    return complaint


@router.post("/{complaint_id}/reopen", response_model=schemas.ComplaintOut)
def reopen(
    complaint_id: int,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    """Customers can reopen their resolved (not closed) complaints."""
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if current.role == "customer" and complaint.customer_id != current.id:
        raise HTTPException(status_code=403, detail="Not your complaint")
    if complaint.status != "resolved":
        raise HTTPException(status_code=400, detail="Only resolved complaints can be reopened")
    try:
        crud.change_status(
            db, complaint=complaint, new_status="in_progress",
            actor=current, note="Reopened by customer",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if complaint.assigned_agent:
        notify(
            db, user=complaint.assigned_agent,
            title=f"{complaint.complaint_code} reopened",
            message="The customer reopened this complaint.",
            kind="status_change",
            complaint_id=complaint.id,
        )
    db.commit()
    db.refresh(complaint)
    return complaint


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

@router.get("/{complaint_id}/history", response_model=list[schemas.ComplaintHistoryOut])
def history(
    complaint_id: int,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    _ensure_can_view(complaint, current)
    return (
        db.query(models.ComplaintHistory)
        .filter(models.ComplaintHistory.complaint_id == complaint_id)
        .order_by(models.ComplaintHistory.created_at)
        .all()
    )


# ---------------------------------------------------------------------------
# Attachments
# ---------------------------------------------------------------------------

@router.post(
    "/{complaint_id}/attachments",
    response_model=schemas.AttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
def upload_attachment(
    complaint_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    _ensure_can_view(complaint, current)

    # Validate extension
    suffix = Path(file.filename or "").suffix.lower()
    if suffix and suffix not in ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_EXT)}",
        )

    data = file.file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB)")

    folder = UPLOAD_DIR / str(complaint_id)
    folder.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid4().hex}{suffix}"
    stored_path = folder / stored_name
    stored_path.write_bytes(data)

    att = models.Attachment(
        complaint_id=complaint_id,
        uploader_id=current.id,
        file_name=file.filename or stored_name,
        stored_path=str(stored_path),
        content_type=file.content_type,
        size_bytes=len(data),
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    return att


@router.get("/{complaint_id}/attachments", response_model=list[schemas.AttachmentOut])
def list_attachments(
    complaint_id: int,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    _ensure_can_view(complaint, current)
    return (
        db.query(models.Attachment)
        .filter(models.Attachment.complaint_id == complaint_id)
        .order_by(models.Attachment.created_at)
        .all()
    )


@router.get("/{complaint_id}/attachments/{attachment_id}/download")
def download_attachment(
    complaint_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    _ensure_can_view(complaint, current)
    att = db.get(models.Attachment, attachment_id)
    if not att or att.complaint_id != complaint_id:
        raise HTTPException(status_code=404, detail="Attachment not found")
    path = Path(att.stored_path)
    if not path.exists():
        raise HTTPException(status_code=410, detail="File no longer available")
    return FileResponse(path=path, filename=att.file_name, media_type=att.content_type or "application/octet-stream")


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

@router.post(
    "/{complaint_id}/feedback",
    response_model=schemas.FeedbackOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_feedback(
    complaint_id: int,
    payload: schemas.FeedbackIn,
    db: Session = Depends(get_db),
    current: models.User = Depends(get_current_user),
):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if current.role != "customer" or complaint.customer_id != current.id:
        raise HTTPException(status_code=403, detail="Only the complaint owner can leave feedback")
    if complaint.status not in {"resolved", "closed"}:
        raise HTTPException(status_code=400, detail="Feedback is only accepted on resolved or closed complaints")
    fb = crud.upsert_feedback(db, complaint=complaint, customer=current, payload=payload)
    db.commit()
    db.refresh(fb)
    return fb


# ---------------------------------------------------------------------------
# SLA check (admin/supervisor)
# ---------------------------------------------------------------------------

@router.post("/check-sla", response_model=schemas.SLACheckResult)
def check_sla(
    db: Session = Depends(get_db),
    current: models.User = Depends(require_roles("supervisor", "admin")),
):
    """Find any complaints past their SLA window, escalate them, notify the
    customer + supervisors, and report what changed."""
    candidates_count = (
        db.query(models.Complaint)
        .filter(models.Complaint.status.notin_(["resolved", "closed"]))
        .count()
    )
    newly_escalated = escalate_overdue(db)
    codes: list[str] = []
    for c in newly_escalated:
        codes.append(c.complaint_code)
        notify(
            db, user=c.customer,
            title=f"{c.complaint_code} escalated",
            message="Your complaint has exceeded the SLA window and has been escalated for priority handling.",
            kind="escalated",
            complaint_id=c.id,
        )
        if c.assigned_agent:
            notify(
                db, user=c.assigned_agent,
                title=f"{c.complaint_code} escalated (SLA breached)",
                message=f"Complaint {c.complaint_code} breached its SLA window and was escalated.",
                kind="escalated",
                complaint_id=c.id,
            )
        for sup in db.query(models.User).filter(models.User.role.in_(["supervisor", "admin"])).all():
            notify(
                db, user=sup,
                title=f"SLA breach: {c.complaint_code}",
                message=f"{c.subject} (priority={c.priority}) was due {c.sla_due_at.isoformat()}",
                kind="escalated",
                complaint_id=c.id,
            )
    db.commit()
    return schemas.SLACheckResult(
        checked=candidates_count,
        newly_escalated=len(newly_escalated),
        escalated_codes=codes,
    )
