"""
seed.py
-------
Idempotent seed data for the CCRTS database.

Run automatically on app startup if the users table is empty.  Creates:
    - 1 admin, 1 supervisor, 2 agents, 3 customers
    - 7 complaint categories from the problem statement
    - ~10 sample complaints across statuses & priorities

Default password for every seeded user: "password123"
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from . import models
from .security import hash_password
from .sla import compute_due

DEFAULT_PASSWORD = "password123"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _users(db: Session) -> dict[str, models.User]:
    seed_users = [
        ("Admin User", "admin@ccrts.example.com", "admin", "+91-9000000001"),
        ("Sara Supervisor", "supervisor@ccrts.example.com", "supervisor", "+91-9000000002"),
        ("Aman Agent", "aman.agent@ccrts.example.com", "agent", "+91-9000000003"),
        ("Priya Agent", "priya.agent@ccrts.example.com", "agent", "+91-9000000004"),
        ("Rahul Customer", "rahul@example.com", "customer", "+91-9100000001"),
        ("Ananya Customer", "ananya@example.com", "customer", "+91-9100000002"),
        ("Karthik Customer", "karthik@example.com", "customer", "+91-9100000003"),
    ]
    out: dict[str, models.User] = {}
    for name, email, role, phone in seed_users:
        u = models.User(
            name=name,
            email=email,
            phone=phone,
            password_hash=hash_password(DEFAULT_PASSWORD),
            role=role,
        )
        db.add(u)
        out[email] = u
    db.flush()
    return out


def _categories(db: Session) -> dict[str, models.Category]:
    seeds = [
        ("Billing Issues", "Invoice errors, double charges, refunds"),
        ("Service Disruption", "Outages or degraded service"),
        ("Product Defects", "Damaged or defective products"),
        ("Technical Problems", "App errors, login problems, etc."),
        ("Delivery Delays", "Shipments running late"),
        ("Account Issues", "Profile, settings, password recovery"),
        ("Customer Service Complaints", "Agent behaviour, communication issues"),
    ]
    out: dict[str, models.Category] = {}
    for name, desc in seeds:
        c = models.Category(name=name, description=desc)
        db.add(c)
        out[name] = c
    db.flush()
    return out


def _complaints(
    db: Session,
    users: dict[str, models.User],
    cats: dict[str, models.Category],
) -> None:
    now = _utcnow()
    rahul = users["rahul@example.com"]
    ananya = users["ananya@example.com"]
    karthik = users["karthik@example.com"]
    aman = users["aman.agent@ccrts.example.com"]
    priya = users["priya.agent@ccrts.example.com"]

    samples = [
        (rahul, "Billing Issues", "Double-charged for monthly plan",
         "I was charged twice for my January subscription. Please refund the duplicate amount.",
         "high", "assigned", 6, aman, None),
        (rahul, "Technical Problems", "Cannot login from mobile app",
         "Mobile app shows 'Invalid credentials' even with correct password. Web login works fine.",
         "medium", "in_progress", 18, priya, None),
        (ananya, "Delivery Delays", "Order #4521 delayed by a week",
         "Promised delivery date was last Monday. No update from courier. Order ID 4521.",
         "medium", "resolved", 30, aman,
         "Courier rescheduled, package delivered on Friday. Customer confirmed receipt."),
        (ananya, "Service Disruption", "Internet outage in our area",
         "No internet since yesterday evening. Multiple neighbours affected.",
         "critical", "escalated", 8, aman, None),
        (karthik, "Product Defects", "Headphones stopped working in 3 days",
         "Right earbud has no audio. Tried different devices. Want replacement.",
         "high", "open", 2, None, None),
        (karthik, "Account Issues", "Forgot password reset link not arriving",
         "Requested password reset 3 times. No email received in inbox or spam.",
         "low", "pending_customer", 24, priya, None),
        (rahul, "Customer Service Complaints", "Rude agent on last call",
         "Agent was dismissive and disconnected the call abruptly. Please review.",
         "medium", "resolved", 60, priya,
         "Reviewed call recording, coached the agent. Apology email sent."),
        (ananya, "Billing Issues", "Wrong tax applied on invoice",
         "Invoice shows 18% GST instead of 12%. Need corrected invoice for filing.",
         "low", "assigned", 5, priya, None),
        (karthik, "Technical Problems", "Dashboard charts not loading",
         "Charts on the reports page spin forever. Console shows 500 error.",
         "high", "in_progress", 3, aman, None),
        (rahul, "Delivery Delays", "Missing items in last order",
         "Received only 2 of 4 ordered items. Packing slip says 4.",
         "medium", "closed", 96, aman,
         "Missing items reshipped and delivered. Closed after customer confirmation."),
    ]

    for idx, (cust, cat_name, subject, desc, prio, status_val, age_h, agent, resolution) in enumerate(samples, start=1):
        created = now - timedelta(hours=age_h)
        due = compute_due(prio, started_at=created)
        code = f"CCRTS-{idx:06d}"
        c = models.Complaint(
            complaint_code=code,
            customer_id=cust.id,
            category_id=cats[cat_name].id,
            subject=subject,
            description=desc,
            priority=prio,
            status=status_val,
            assigned_agent_id=agent.id if agent else None,
            resolution_notes=resolution,
            sla_due_at=due,
            created_at=created,
            updated_at=created,
            escalated_at=created + timedelta(hours=1) if status_val == "escalated" else None,
            resolved_at=created + timedelta(hours=max(age_h - 1, 1)) if status_val in {"resolved", "closed"} else None,
            closed_at=created + timedelta(hours=max(age_h - 0.5, 1.0)) if status_val == "closed" else None,
        )
        db.add(c)
        db.flush()

        db.add(
            models.ComplaintHistory(
                complaint_id=c.id,
                actor_id=cust.id,
                event="created",
                new_value="open",
                note="Seeded complaint",
                created_at=created,
            )
        )
        if agent:
            db.add(
                models.ComplaintHistory(
                    complaint_id=c.id,
                    actor_id=agent.id,
                    event="assigned",
                    new_value=str(agent.id),
                    note=f"Assigned to {agent.name}",
                    created_at=created + timedelta(minutes=10),
                )
            )
        if status_val != "open":
            db.add(
                models.ComplaintHistory(
                    complaint_id=c.id,
                    actor_id=(agent.id if agent else None),
                    event="status_change",
                    old_value="open",
                    new_value=status_val,
                    note="Seeded transition",
                    created_at=created + timedelta(minutes=30),
                )
            )
        if resolution:
            db.add(
                models.ComplaintHistory(
                    complaint_id=c.id,
                    actor_id=(agent.id if agent else None),
                    event="resolution_added",
                    note=resolution[:200],
                    created_at=created + timedelta(hours=max(age_h - 1, 1)),
                )
            )

    resolved = db.query(models.Complaint).filter(models.Complaint.status == "resolved").first()
    if resolved:
        db.add(
            models.Feedback(
                complaint_id=resolved.id,
                customer_id=resolved.customer_id,
                rating=4,
                comments="Resolution was good, but it took longer than expected.",
            )
        )


def run(db: Session) -> bool:
    """Idempotent: only seeds when users table is empty.  Returns True if seeded."""
    if db.query(models.User).count() > 0:
        return False
    users = _users(db)
    cats = _categories(db)
    _complaints(db, users, cats)
    db.commit()
    return True
