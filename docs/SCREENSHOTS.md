# Screenshots Capture Guide

Save every screenshot as PNG in the top-level `screenshots/` folder using
the filenames below — the README references them implicitly through this guide.

Capture at 1440 × 900 minimum. Hide any open dev-tools panes.

## UI screens (frontend)

| # | Filename | What to capture | How |
| --- | --- | --- | --- |
| 1 | `01_login.png` | Login page with demo-account quick buttons visible | Visit `http://localhost:5173/login` |
| 2 | `02_register.png` | Customer registration form | Click "Create a customer account" |
| 3 | `03_dashboard_admin.png` | Admin dashboard showing stat tiles, by-status / by-priority cards, recent complaints | Sign in as admin, land on `/` |
| 4 | `04_dashboard_customer.png` | Customer dashboard (scoped to their complaints) | Sign in as `rahul@example.com` |
| 5 | `05_complaints_list.png` | Complaints listing with filters applied | `/complaints`, set status=`in_progress` |
| 6 | `06_complaint_new.png` | Complaint registration form with category + priority | `/complaints/new` (as customer) |
| 7 | `07_complaint_details.png` | Complaint details with history timeline, attachments, status controls | `/complaints/1` |
| 8 | `08_workflow_assign.png` | Assigning a complaint to an agent (supervisor view) | Pick an agent from the dropdown, click Assign |
| 9 | `09_workflow_resolve.png` | Adding resolution notes and marking resolved (agent view) | Type into "Add resolution", click "Mark as resolved" |
| 10 | `10_feedback.png` | Customer leaving 5-star feedback | Sign in as the complaint owner, after resolution |
| 11 | `11_escalations.png` | Escalations queue (supervisor) | `/escalations` |
| 12 | `12_reports.png` | Agent performance report | `/reports` |
| 13 | `13_users.png` | Admin user management with role dropdown | `/users` |
| 14 | `14_notifications.png` | Notification bell with unread badge, dropdown open | Click the bell icon |

## API screens (Swagger + Postman)

| # | Filename | What to capture | How |
| --- | --- | --- | --- |
| 15 | `15_swagger_overview.png` | Swagger UI showing all groups | `http://localhost:8000/docs` |
| 16 | `16_swagger_complaint_create.png` | "POST /complaints" expanded with sample body and 201 response | In Swagger, "Try it out" → Execute |
| 17 | `17_postman_login.png` | Postman: Auth → Login (admin) succeeded, token captured | Run `Login (admin)` request |
| 18 | `18_postman_create_complaint.png` | Postman: Complaints → Create complaint (customer) returns 201 | After running Login (customer) |
| 19 | `19_postman_422.png` | Postman: Create complaint — short subject (422) showing the uniform error shape | The negative request in the collection |
| 20 | `20_postman_404.png` | Postman: Get one — 404 | The negative request in the collection |

## SLA + escalation demo

| # | Filename | What to capture | How |
| --- | --- | --- | --- |
| 21 | `21_sla_check.png` | Dashboard banner "Newly escalated: 2 — CCRTS-000004, CCRTS-000009" after clicking "Run SLA check" | Sign in as admin, click the button |
| 22 | `22_email_log.png` | A snippet of `backend/logs/emails.log` showing one of the notifications | Open the file in VS Code / Notepad |

## Smoke test

| # | Filename | What to capture |
| --- | --- | --- |
| 23 | `23_smoke_test.png` | PowerShell window showing `py backend\smoke_test.py` output with all PASS lines and totals |

## Database evidence

| # | Filename | What to capture | How |
| --- | --- | --- | --- |
| 24 | `24_db_sqlite_browser.png` | `backend/ccrts.db` opened in DB Browser for SQLite showing the `complaints` table | Install [DB Browser for SQLite](https://sqlitebrowser.org/) |
| 25 | `25_schema_sql.png` | `database/schema.sql` open in VS Code | Just open the file |

## Phase 2 — ETL & Analytics

| # | Filename | What to capture | How |
| --- | --- | --- | --- |
| 26 | `26_dataset_csv.png` | `datasets/complaints_dataset.csv` open in VS Code / Excel showing messy raw rows (mixed-case priorities, status variants) | Open the file |
| 27 | `27_etl_run_cli.png` | PowerShell output of `py -m etl.run_etl` showing "Extracted N", "Transformed N", "Loaded N", "ETL run #X — success" | Run from repo root |
| 28 | `28_analytics_dashboard.png` | `/analytics` page (as supervisor or admin) showing KPI tiles + SLA breaches table + categories | Sign in as supervisor, visit `/analytics` |
| 29 | `29_analytics_agents.png` | Agent performance section with the green resolved bars + ETL run history table | Scroll down on `/analytics` |
| 30 | `30_analytics_refresh.png` | "ETL run #X complete — 285 rows loaded" success banner after clicking "Run ETL refresh" | Click the button |
| 31 | `31_etl_smoke_test.png` | PowerShell output of `py -m etl.test_etl` showing all PASS lines | Run from repo root |
| 32 | `32_analytics_403.png` | Browser or Postman showing 403 when a non-supervisor hits `/analytics/summary` | Sign in as customer or use Postman |

After capture, the `screenshots/` folder should contain 32 PNGs
(25 Phase 1 + 7 Phase 2).
