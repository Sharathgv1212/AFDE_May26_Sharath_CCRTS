# CCRTS — API Reference

Base URL (local dev): `http://localhost:8000`

All authenticated endpoints expect an opaque session token issued by
`POST /auth/login` or `POST /auth/register`, sent as:

```
Authorization: Bearer <token>
```

All request and response bodies are JSON unless noted otherwise.

---

## Response shapes

### Success

Standard FastAPI / Pydantic JSON. See per-endpoint examples below.

### 422 Validation failed

```json
{
  "detail": "Validation failed",
  "errors": [
    { "field": "body.email", "message": "value is not a valid email address" }
  ]
}
```

### 4xx error

```json
{ "detail": "Human-readable message" }
```

---

## Meta

### `GET /health`

```bash
curl http://localhost:8000/health
# { "status": "ok" }
```

---

## Auth

### `POST /auth/register`

Public registration (always creates a `customer`).

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Neha Customer",
    "email": "neha@example.com",
    "phone": "+91-9000000099",
    "password": "secret123"
  }'
```

Response **201**:

```json
{
  "token": "abc...xyz",
  "user": { "id": 8, "name": "Neha Customer", "email": "neha@example.com", "role": "customer", "created_at": "..." }
}
```

### `POST /auth/login`

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@ccrts.example.com","password":"password123"}'
```

Response **200**: same shape as `/auth/register`.

### `POST /auth/logout`

```bash
curl -X POST http://localhost:8000/auth/logout \
  -H "Authorization: Bearer $TOKEN"
# 204 No Content
```

### `GET /auth/me`

```bash
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/auth/me
```

---

## Users  *(admin / supervisor)*

### `GET /users?role=agent&search=aman`

Returns `UserOut[]`.

### `POST /users` *(admin only)*

```bash
curl -X POST http://localhost:8000/users \
  -H "Authorization: Bearer $ADMIN" -H "Content-Type: application/json" \
  -d '{"name":"New Agent","email":"new.agent@ccrts.example.com","password":"password123","role":"agent"}'
```

### `GET /users/{id}` · `PATCH /users/{id}`

`PATCH` accepts `name`, `phone`, `role`.

---

## Categories

### `GET /categories`

Any authenticated user.

### `POST /categories` *(admin only)*

```json
{ "name": "Refund Disputes", "description": "Customer refund requests" }
```

---

## Complaints

### `POST /complaints`

```bash
curl -X POST http://localhost:8000/complaints \
  -H "Authorization: Bearer $CUST" -H "Content-Type: application/json" \
  -d '{
    "subject": "Wrong tax on invoice",
    "description": "Invoice shows 18% GST instead of 12%.",
    "category_id": 1,
    "priority": "high"
  }'
```

Response **201** includes `complaint_code` (e.g., `CCRTS-000011`) and
auto-computed `sla_due_at`.

### `GET /complaints`

Query params:

| param | type | notes |
| --- | --- | --- |
| `status` | string | one of `open / assigned / in_progress / pending_customer / escalated / resolved / closed` |
| `priority` | string | `low / medium / high / critical` |
| `category_id` | int | |
| `assigned_agent_id` | int | |
| `customer_id` | int | (staff only) |
| `q` | string | search subject/description/code |
| `skip`, `limit` | int | pagination |

Role scoping:
- customer sees only their complaints
- agent sees their assigned complaints (unless overridden by filters)
- supervisor / admin see everything

### `GET /complaints/{id}` · `GET /complaints/code/{code}`

Returns `ComplaintDetail` (includes `customer`, `assigned_agent`,
`category`, `history[]`, `attachments[]`, `feedback?`).

### `PATCH /complaints/{id}` *(staff)*

Update `subject`, `description`, `category_id`, `priority` (recomputes SLA),
`assigned_agent_id`, `resolution_notes`.

### `POST /complaints/{id}/assign` *(supervisor / admin)*

```json
{ "agent_id": 3 }
```

### `POST /complaints/{id}/status` *(staff)*

```json
{ "status": "in_progress", "note": "Investigating" }
```

Allowed transitions (enforced server-side):

```
open             -> assigned, in_progress, escalated, closed
assigned         -> in_progress, pending_customer, escalated, resolved
in_progress      -> pending_customer, escalated, resolved
pending_customer -> in_progress, resolved, escalated
escalated        -> in_progress, resolved
resolved         -> closed, in_progress   (reopen)
closed           -> (terminal)
```

### `POST /complaints/{id}/resolve` *(staff)*

```json
{ "resolution_notes": "Refund issued via original payment method" }
```

### `POST /complaints/{id}/reopen` *(customer of record, or staff)*

Only allowed when current status is `resolved`.

### `GET /complaints/{id}/history`

Returns chronological audit entries.

### Attachments

```bash
# Upload (multipart)
curl -X POST http://localhost:8000/complaints/1/attachments \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@C:\\Users\\sharathbabu.gv\\Pictures\\receipt.png"

# List
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/complaints/1/attachments

# Download
curl -H "Authorization: Bearer $TOKEN" -OJ \
  http://localhost:8000/complaints/1/attachments/2/download
```

Allowed extensions: `png, jpg, jpeg, gif, pdf, txt, log, csv, doc, docx`.
Max 5 MB per file. Files are saved under `backend/uploads/<complaint_id>/`.

### `POST /complaints/{id}/feedback` *(complaint owner)*

```json
{ "rating": 5, "comments": "Quick fix, thanks" }
```

Only accepted when status is `resolved` or `closed`. One feedback per complaint
(re-posting updates the existing one).

### `POST /complaints/check-sla` *(supervisor / admin)*

Scans active complaints; any past their SLA window flips to `escalated`
and triggers notifications. Response:

```json
{ "checked": 7, "newly_escalated": 2, "escalated_codes": ["CCRTS-000004", "CCRTS-000009"] }
```

---

## Notifications

### `GET /notifications?unread_only=true&limit=20`

### `GET /notifications/unread-count`

```json
{ "unread": 4 }
```

### `POST /notifications/mark-read`

```json
{ "ids": [3, 5] }     // or { "ids": null } to mark all as read
```

---

## Dashboard

### `GET /dashboard/stats`

Role-scoped (customers see only their data). Sample:

```json
{
  "total_complaints": 11,
  "open_complaints": 1,
  "in_progress_complaints": 2,
  "resolved_complaints": 3,
  "closed_complaints": 1,
  "escalated_complaints": 1,
  "sla_breaches": 1,
  "avg_resolution_hours": 61.0,
  "by_priority": { "low": 2, "medium": 4, "high": 4, "critical": 1 },
  "by_category": { "Billing Issues": 2, ... },
  "by_status": { "open": 1, "assigned": 2, ... },
  "recent_complaints": [ /* last 5 */ ]
}
```

### `GET /dashboard/agents` *(supervisor / admin)*

```json
[
  { "agent_id": 3, "agent_name": "Aman Agent", "assigned": 5, "resolved": 3, "avg_resolution_hours": 24.5 }
]
```

---

## Search

### `GET /search/complaints`

Same filters as `GET /complaints` plus:

- `created_from` / `created_to` (ISO-8601 timestamps)

Examples:

```bash
# Free-text + priority filter
curl -H "Authorization: Bearer $T" \
  "http://localhost:8000/search/complaints?q=charged&priority=high"

# Time range
curl -H "Authorization: Bearer $T" \
  "http://localhost:8000/search/complaints?created_from=2026-05-01T00:00:00&created_to=2026-05-31T23:59:59"
```

---

## Analytics  *(Phase 2 — supervisor / admin)*

These endpoints are powered by pre-computed tables that the ETL pipeline
populates (`etl/run_etl.py`). Nothing is computed on demand here except in
`POST /analytics/refresh`, which runs the pipeline in-process.

### `GET /analytics/summary`

Top-level KPI tiles for the dashboard.

```json
{
  "fact_rows": 285,
  "sla_breaches": 235,
  "breach_rate_pct": 82.5,
  "avg_resolution_hours": 41.2,
  "avg_satisfaction": 3.4,
  "categories": 7,
  "last_run": {
    "id": 4,
    "source": "datasets/complaints_dataset.csv",
    "started_at": "2026-05-21T10:14:21",
    "finished_at": "2026-05-21T10:14:22",
    "rows_extracted": 285,
    "rows_loaded": 285,
    "status": "success"
  }
}
```

### `GET /analytics/sla-breaches`

```json
[
  { "bucket_date": "2026-05-19", "total": 4, "breaches": 3 },
  { "bucket_date": "2026-05-20", "total": 6, "breaches": 5 }
]
```

### `GET /analytics/category-trends`

```json
[
  {
    "category": "Billing Issues",
    "total": 48,
    "breaches": 38,
    "avg_resolution_hours": 42.1
  }
]
```

### `GET /analytics/resolution-trends`

Monthly average resolution time, sliced by priority.

```json
[
  { "month": "2026-01", "priority": "high",     "avg_resolution_hours": 21.3, "complaints": 11 },
  { "month": "2026-01", "priority": "critical", "avg_resolution_hours":  3.8, "complaints":  3 }
]
```

### `GET /analytics/agent-performance`

```json
[
  {
    "agent_id": 3,
    "agent_name": "Aman Agent",
    "assigned": 64,
    "resolved": 41,
    "breached": 52,
    "avg_resolution_hours": 38.9,
    "avg_rating": 3.6
  }
]
```

### `GET /analytics/runs`

ETL run history, newest first. Includes failed runs.

```json
[
  {
    "id": 4,
    "source": "datasets/complaints_dataset.csv",
    "started_at": "2026-05-21T10:14:21",
    "finished_at": "2026-05-21T10:14:22",
    "rows_extracted": 285,
    "rows_loaded": 285,
    "status": "success",
    "message": null
  }
]
```

### `POST /analytics/refresh`

Runs the ETL pipeline in-process against `datasets/complaints_dataset.csv`
(or whatever the server-side default is). Returns:

```json
{
  "etl_run_id": 5,
  "rows_extracted": 285,
  "rows_loaded": 285,
  "status": "success"
}
```

A 500 with `detail` is returned if the pipeline fails; the failure is still
recorded in `etl_runs` so it shows up in `/analytics/runs`.

---

## SLA reference

| Priority | Resolution window |
| --- | --- |
| `low` | 72 hours |
| `medium` | 48 hours |
| `high` | 24 hours |
| `critical` | 4 hours |

`sla_due_at = created_at + window`.

Changing a complaint's `priority` (via `PATCH /complaints/{id}`) recomputes
`sla_due_at` relative to the original `created_at`.
