# CCRTS — Customer Complaint & Resolution Tracking System

**Repo:** `AFDE_Jan26_Sharath_CCRTS`
**Batch:** AFDE Jan 26 · **Project code:** CCRTS · **Author:** Sharath

A centralized web platform for registering, assigning, tracking, escalating,
and resolving customer complaints, with role-based access for customers,
support agents, supervisors, and administrators.

---

## 1. Project overview

CCRTS gives organizations a single place to:

- Capture complaints from customers with category, priority, description, and attachments
- Auto-generate complaint codes (`CCRTS-000001`, …) and SLA windows by priority
- Assign complaints to agents and progress them through a workflow
  (`open → assigned → in_progress → pending_customer → escalated → resolved → closed`)
- Auto-escalate any complaint that breaches its SLA window
- Notify customers, agents, and supervisors in-app (with a parallel email log)
- Surface dashboards, agent performance, and SLA-breach counts
- Collect post-resolution feedback (1–5 stars + comments)

CCRTS Phase 2 adds an ETL pipeline (Pandas) on top of Phase 1: it ingests a
complaint dataset (CSV), cleans / normalizes it, computes SLA breaches and
aggregate metrics, and loads the results into analytics tables that power a
new supervisor/admin **Analytics** dashboard.

## 2. Features implemented (Phase 1)

| Module | What's in it |
| --- | --- |
| **Auth & roles** | Register, login, logout, `/auth/me`, bcrypt-hashed passwords, UUID session tokens, role-based dependencies (`customer / agent / supervisor / admin`) |
| **User management** | Admin can create / list / re-role users |
| **Categories** | Seeded with the 7 from the spec; admin can add more |
| **Complaints** | CRUD, assignment, status transitions (validated), resolution notes, reopen, history audit trail |
| **SLA engine** | Per-priority resolution windows (4 / 24 / 48 / 72 h); `POST /complaints/check-sla` finds & escalates breaches |
| **Attachments** | Multipart upload, files stored under `backend/uploads/<complaint_id>/`, streamed download endpoint |
| **Notifications** | In-app feed + bell with unread badge; every notification also lands in `backend/logs/emails.log` |
| **Dashboard** | Totals, by status / priority / category, SLA breaches, average resolution time |
| **Reports** | Agent performance (assigned / resolved / avg resolution time) |
| **Search & filter** | `/search/complaints` with `q`, `status`, `priority`, `category_id`, `assigned_agent_id`, `customer_id`, `created_from`, `created_to` |
| **Feedback** | 1–5 star rating + comments, one per complaint |

## 2b. Features added in Phase 2 (ETL & Analytics)

| Module | What's in it |
| --- | --- |
| **Dataset** | `datasets/complaints_dataset.csv` — 285 synthetic complaint records with intentionally messy data (mixed-case priorities, status variants, whitespace, missing values) so the cleaning step has real work to do |
| **ETL — Extract** | `etl/extract.py` reads the CSV/XLSX with Pandas, validates expected columns, returns a raw DataFrame |
| **ETL — Transform** | `etl/transform.py` normalizes priority aliases (`urgent → critical`, `med → medium`), folds status casing, parses timestamps, recomputes `sla_due_at`, derives `sla_breach`, and pre-aggregates four reporting views (daily breaches, category summary, monthly resolution trend, agent performance) |
| **ETL — Load** | `etl/load.py` truncate-and-loads the five analytics tables and records the run in `etl_runs` (start/finish, rows extracted/loaded, status) |
| **Orchestrator** | `etl/run_etl.py` — CLI entry point: `py -m etl.run_etl` |
| **Analytics API** | `/analytics/summary`, `/analytics/sla-breaches`, `/analytics/category-trends`, `/analytics/resolution-trends`, `/analytics/agent-performance`, `/analytics/runs`, `POST /analytics/refresh` (all supervisor/admin only) |
| **Analytics page** | New `/analytics` route in the React app with KPI tiles, SLA-breach-per-day visualization, category breakdown, monthly resolution trend by priority, agent performance, ETL run history, and a "Run ETL refresh" button |

## 3. Technology stack

| Layer | Choice |
| --- | --- |
| Frontend | React 18 + Vite, axios, React Router v6, plain CSS (no Tailwind / Bootstrap) |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2 (declarative `Mapped` style), bcrypt, python-multipart |
| Database | SQLite (file at `backend/ccrts.db`, auto-created and seeded on first boot) |
| ETL (Phase 2) | Python 3, Pandas, NumPy, openpyxl, SQLAlchemy (same DB, separate `analytics_*` tables) |
| Tools | Postman collection in `docs/`, smoke test in `backend/smoke_test.py`, ETL smoke test in `etl/test_etl.py` |

## 4. Repository structure

```
AFDE_Jan26_Sharath_CCRTS/
├── backend/
│   ├── __init__.py
│   ├── main.py            # FastAPI app, CORS, 422 handler
│   ├── db.py              # SQLAlchemy engine + Base + get_db
│   ├── models.py          # ORM models
│   ├── schemas.py         # Pydantic v2 schemas
│   ├── crud.py            # data-access helpers
│   ├── security.py        # password hashing, sessions, role deps
│   ├── sla.py             # SLA computation & escalation
│   ├── notifications.py   # in-app + email-log helper
│   ├── seed.py            # demo seed (idempotent)
│   ├── smoke_test.py      # end-to-end test runner
│   ├── routers/
│   │   ├── auth.py
│   │   ├── categories.py
│   │   ├── complaints.py
│   │   ├── notifications.py
│   │   ├── dashboard.py
│   │   ├── search.py
│   │   └── analytics.py   # Phase 2: ETL-backed analytics endpoints
│   ├── uploads/           # created at runtime per-complaint
│   └── logs/              # backend/logs/emails.log (fake "emails")
├── etl/                   # Phase 2 — ETL pipeline (Pandas)
│   ├── __init__.py
│   ├── extract.py         # CSV / XLSX -> DataFrame
│   ├── transform.py       # normalize + aggregate 5 analytics views
│   ├── load.py            # truncate-and-load into analytics_* tables
│   └── run_etl.py         # CLI:  py -m etl.run_etl
├── datasets/
│   └── complaints_dataset.csv   # 285 synthetic complaint records (Phase 2)
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx
│       ├── main.jsx
│       ├── api.js
│       ├── styles.css
│       ├── components/    Badge, StarRating, Navbar
│       ├── pages/         Login, Register, Dashboard, ComplaintsList,
│       │                  ComplaintNew, ComplaintDetails, Reports, Users
│       └── services/      auth.jsx, complaints.js
├── database/
│   └── schema.sql         # DDL + seed (documentation; runtime uses ORM)
├── docs/
│   ├── API.md             # endpoint reference + curl examples
│   ├── CCRTS.postman_collection.json
│   ├── SCREENSHOTS.md     # what to capture & where
│   └── COMMIT_PLAN.md     # 3-day commit messages
├── screenshots/           # final PNGs go here
├── .gitignore
├── README.md
├── requirements.txt
├── start_backend.ps1
├── start_frontend.ps1
└── cleanup_null_bytes.ps1   # one-time helper if you see import errors
```

## 5. Setup & run (Windows PowerShell)

### Prerequisites

- Python 3.14 (or any 3.10+) at `python` / `py` on PATH
- Node 22 with npm
- PowerShell (cmd.exe is disabled in some setups — that's fine, this project
  doesn't need cmd)

### One-time: tell npm to use PowerShell

```powershell
npm config set script-shell "powershell.exe"
```

### Backend

```powershell
cd C:\Users\sharathbabu.gv\Downloads\AFDE_Jan26_Sharath_CCRTS
py -m pip install -r requirements.txt
py -m uvicorn backend.main:app --reload
```

Backend will be on `http://localhost:8000`.
First run creates `backend/ccrts.db` and seeds demo users + complaints.

Swagger UI: <http://localhost:8000/docs> · ReDoc: <http://localhost:8000/redoc>

You can also just run `.\start_backend.ps1`.

### Frontend (separate PowerShell window)

```powershell
cd C:\Users\sharathbabu.gv\Downloads\AFDE_Jan26_Sharath_CCRTS\frontend
npm install
npm run dev
```

Frontend will be on `http://localhost:5173`.

Or run `.\start_frontend.ps1` from the repo root.

### Smoke test (backend must be running)

```powershell
cd C:\Users\sharathbabu.gv\Downloads\AFDE_Jan26_Sharath_CCRTS
py backend\smoke_test.py
```

Prints PASS / FAIL for every endpoint and exits non-zero on any failure.

### Demo accounts (password for all: `password123`)

| Role | Email |
| --- | --- |
| Admin | `admin@ccrts.example.com` |
| Supervisor | `supervisor@ccrts.example.com` |
| Agent | `aman.agent@ccrts.example.com` |
| Agent | `priya.agent@ccrts.example.com` |
| Customer | `rahul@example.com` |
| Customer | `ananya@example.com` |
| Customer | `karthik@example.com` |

The Login page has quick-fill buttons for these accounts.

### Got Python import errors like "source code contains null bytes"?

If you downloaded the project from Cowork and Python complains about null
bytes in some files, run the cleanup script once:

```powershell
cd C:\Users\sharathbabu.gv\Downloads\AFDE_Jan26_Sharath_CCRTS
.\cleanup_null_bytes.ps1
```

It strips any trailing null bytes that the file mount may have appended.

## 6. API at a glance

See `docs/API.md` for the full reference (with curl examples) and
`docs/CCRTS.postman_collection.json` for an importable Postman collection
covering positive + 422 + 404 cases.

| Method | Path | Roles |
| --- | --- | --- |
| GET | `/health` | public |
| POST | `/auth/register` | public |
| POST | `/auth/login` | public |
| POST | `/auth/logout` | authenticated |
| GET | `/auth/me` | authenticated |
| GET | `/users` | admin, supervisor |
| POST | `/users` | admin |
| GET / PATCH | `/users/{id}` | admin |
| GET | `/categories` | authenticated |
| POST | `/categories` | admin |
| POST | `/complaints` | any (becomes customer's complaint) |
| GET | `/complaints` | scoped by role |
| GET | `/complaints/{id}` | scoped |
| GET | `/complaints/code/{code}` | scoped |
| PATCH | `/complaints/{id}` | agent, supervisor, admin |
| POST | `/complaints/{id}/assign` | supervisor, admin |
| POST | `/complaints/{id}/status` | agent, supervisor, admin |
| POST | `/complaints/{id}/resolve` | agent, supervisor, admin |
| POST | `/complaints/{id}/reopen` | customer (own), staff |
| GET | `/complaints/{id}/history` | scoped |
| POST / GET | `/complaints/{id}/attachments` | scoped |
| GET | `/complaints/{id}/attachments/{aid}/download` | scoped |
| POST | `/complaints/{id}/feedback` | complaint owner |
| POST | `/complaints/check-sla` | supervisor, admin |
| GET | `/notifications` | authenticated |
| GET | `/notifications/unread-count` | authenticated |
| POST | `/notifications/mark-read` | authenticated |
| GET | `/dashboard/stats` | authenticated (role-scoped) |
| GET | `/dashboard/agents` | supervisor, admin |
| GET | `/search/complaints` | authenticated (role-scoped) |
| GET | `/analytics/summary` | supervisor, admin |
| GET | `/analytics/sla-breaches` | supervisor, admin |
| GET | `/analytics/category-trends` | supervisor, admin |
| GET | `/analytics/resolution-trends` | supervisor, admin |
| GET | `/analytics/agent-performance` | supervisor, admin |
| GET | `/analytics/runs` | supervisor, admin |
| POST | `/analytics/refresh` | supervisor, admin |

## 7. Validation error shape

422 responses use a uniform shape:

```json
{
  "detail": "Validation failed",
  "errors": [
    { "field": "body.email", "message": "value is not a valid email address" }
  ]
}
```

The frontend's `api.js` interceptor reads this into `error.fieldErrors`
so forms can show per-field messages.

## 8. Screenshots

See `screenshots/` and `docs/SCREENSHOTS.md` for the capture checklist:
Login, Dashboard, Complaint registration, Complaint details, Agent queue,
Escalations, Reports, User management, Notifications panel, Swagger UI,
Postman.

## 9. ETL workflow (Phase 2)

The Phase 2 pipeline turns a raw complaints export (CSV/XLSX) into the
analytics tables that drive the **Analytics** page. The same SQLite file
(`backend/ccrts.db`) holds both the operational tables and the
`analytics_*` tables, so no extra infrastructure is needed.

### Source data

`datasets/complaints_dataset.csv` — 285 rows, intentionally messy:

- priorities like `LOW`, `Low`, `low`, `MEDIUM`, `med`, `urgent`, `critical`
- statuses like `IN_PROGRESS`, `in-progress`, `Resolved `, `In Progress`
- a few missing / negative `sla_hours`, whitespace around emails
- spans Jan – May 2026 with `created_at` and (sometimes) `resolved_at`

The cleaning step has real work to do — exactly what Phase 2 asks for.

### Stages

```
+-----------+      +-------------+      +-----------------------+
|  Extract  |  ->  |  Transform  |  ->  |        Load           |
|  (CSV /   |      |  (clean +   |      |  (truncate-and-load   |
|   XLSX)   |      |  aggregate) |      |   analytics_* tables) |
+-----------+      +-------------+      +-----------------------+
       |                  |                          |
       v                  v                          v
   pandas DF        5 output DFs           1 fact + 4 summary
                                            + etl_runs row
```

**Extract (`etl/extract.py`)** — uses `pandas.read_csv` (or `read_excel`),
validates the expected columns, and returns the raw DataFrame.

**Transform (`etl/transform.py`)** — produces five tidy DataFrames:

1. `fact` — one cleaned row per complaint with parsed timestamps,
   normalized `priority` / `status`, recomputed `sla_due_at`, and a derived
   `sla_breach` flag.
2. `sla_breach_daily` — counts of total/breached complaints per day.
3. `category_summary` — per-category totals, breach count, avg resolution.
4. `resolution_trend` — month × priority average resolution hours.
5. `agent_performance` — per-agent assigned / resolved / breached / avg
   resolution / avg rating.

Normalization rules:

| Concern | Rule |
| --- | --- |
| Priority | `low / lo / medium / med / mid / high / hi / critical / crit / urgent` -> one of `low / medium / high / critical` |
| Status | case-fold, replace spaces/hyphens with `_`, then map to canonical names |
| SLA hours | replace negative / missing with the default for that priority (4/24/48/72) |
| Email | `str.strip()` |

**Load (`etl/load.py`)** — opens a SQLAlchemy session, truncates the five
`analytics_*` tables, bulk-inserts the new rows, and appends an `etl_runs`
row recording the source path, start/finish, rows extracted, rows loaded,
and final status (`success` / `failed`). Failures still get recorded so
the dashboard's "ETL run history" shows them.

### Run it

From the repo root, with the venv active and Phase 2 deps installed:

```powershell
py -m pip install -r requirements.txt
py -m etl.run_etl
# Override the input file:
py -m etl.run_etl --source datasets/complaints_dataset.csv
```

You can also trigger the pipeline from the UI: visit `/analytics` as a
supervisor or admin and click **Run ETL refresh** — this calls
`POST /analytics/refresh`, which runs the same pipeline in-process.

### Quick smoke test

`etl/test_etl.py` runs extract -> transform -> load against the bundled
dataset and asserts the five analytics tables ended up non-empty plus the
new `etl_runs` row is `success`.

```powershell
py -m etl.test_etl
```

## 10. Future enhancements

The spec lists these as Phase 2+ items, all of which the current architecture supports:

- AI-based complaint categorization & sentiment analysis
- Chatbot / WhatsApp / SMS / Social channels
- Real SMTP / push notifications
- Multi-language support
- Mobile app
- Cloud deployment (the SQLAlchemy URL is the only thing that has to change to swap SQLite for Postgres)

## 11. Author

**Sharath** · AFDE Jan 26 · `AFDE_Jan26_Sharath_CCRTS`
