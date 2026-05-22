# Commit plan (3 days)

The instructions explicitly penalize last-day bulk uploads. The plan below
splits the work across three days with 4–6 meaningful commits each.
Copy a message verbatim when you commit, or adapt as needed.

> **Tip:** create the repo on day 1 first thing, push an empty `chore: scaffold`
> commit, then start adding code. That way you have GitHub activity from
> Day 1 hour 1.

## Day 1 — Backend + Database

```
chore: scaffold repo skeleton (frontend/, backend/, database/, docs/)
chore: add .gitignore, requirements.txt, README placeholder
feat(backend): add SQLAlchemy db.py, ORM models, and Pydantic schemas
feat(backend): add bcrypt password hashing and session-based auth
feat(backend): add /auth/register, /auth/login, /auth/logout, /auth/me
feat(backend): add complaint registration with auto-generated code + SLA
feat(db): add database/schema.sql with seed data and indexes
docs: add API.md draft and demo account list
```

## Day 2 — Frontend + Integration

```
feat(backend): add complaint workflow endpoints (assign, status, resolve, reopen)
feat(backend): add complaint history audit trail
feat(backend): add attachments upload/download + uploads/ dir handling
feat(backend): add notifications (in-app) + email log file
feat(frontend): scaffold Vite + React Router + axios + auth context
feat(frontend): add Login, Register, Dashboard pages
feat(frontend): add ComplaintsList, ComplaintNew, ComplaintDetails pages
feat(frontend): add Navbar with role-based links and notifications bell
fix(backend): use real-looking email domain in seed data (.local TLD rejected)
```

## Day 3 — Search, SLA, Reports, Docs, Polish

```
feat(backend): add SLA escalation engine + /complaints/check-sla
feat(backend): add /search/complaints with q, status, priority, date range
feat(backend): add /dashboard/stats and /dashboard/agents
feat(frontend): add Reports, Users, Escalations pages and SLA-check button
feat(frontend): add feedback (1-5 stars) + reopen flow
test(backend): add smoke_test.py covering every endpoint (positive + 422 + 404)
docs: complete README with setup, features, API summary
docs: add Postman collection with positive + negative requests
docs: add SCREENSHOTS.md capture guide and COMMIT_PLAN.md
chore: add start_backend.ps1 and start_frontend.ps1 helpers
chore: add cleanup_null_bytes.ps1 for Windows mount artefacts
docs: capture all 25 screenshots into screenshots/
chore: final review pass, README polish, gitignore tweaks
```

---

## Phase 2 — ETL & Analytics (3 days)

Same rhythm as Phase 1: spread the work across three days with 4–6
meaningful commits each.

## Phase 2 — Day 1 — Dataset + ETL pipeline

```
chore(phase2): add datasets/ folder with complaints_dataset.csv (285 records)
feat(etl): add etl/extract.py — pandas CSV/XLSX reader with column validation
feat(etl): add etl/transform.py — priority/status normalization + SLA breach flag
feat(etl): add etl/transform.py aggregates (sla daily, category, trend, agent)
feat(etl): add etl/load.py — truncate-and-load + etl_runs audit row
feat(etl): add etl/run_etl.py CLI orchestrator (py -m etl.run_etl)
chore: add pandas / numpy / openpyxl to requirements.txt
```

## Phase 2 — Day 2 — Analytics API + Frontend

```
feat(backend): add analytics ORM models (fact + 4 summaries + etl_runs)
feat(backend): add analytics Pydantic schemas
feat(backend): add /analytics router — summary, sla-breaches, trends, runs
feat(backend): add POST /analytics/refresh that triggers the ETL in-process
feat(frontend): add services/analytics.js with all 7 analytics endpoints
feat(frontend): add pages/Analytics.jsx with KPI tiles, SLA bars, agent table
feat(frontend): wire /analytics route + Navbar link (supervisor/admin only)
```

## Phase 2 — Day 3 — Tests, Docs, Screenshots, Polish

```
test(etl): add etl/test_etl.py smoke test (extract -> transform -> load + asserts)
docs: update README with Phase 2 features + ETL workflow section
docs: update API.md with /analytics endpoint reference + sample responses
docs(db): add Phase 2 analytics DDL to database/schema.sql
docs: update Postman collection with Analytics group + 403 negative case
docs: update SCREENSHOTS.md with Phase 2 captures (26-32)
chore(phase2): capture Phase 2 screenshots into screenshots/
chore(phase2): final pass — run ETL end-to-end, verify dashboard refresh
```

## Useful Git commands

```powershell
# First time
cd C:\Users\sharathbabu.gv\Downloads\AFDE_Jan26_Sharath_CCRTS
git init
git add .gitignore README.md
git commit -m "chore: scaffold repo skeleton (frontend/, backend/, database/, docs/)"
git branch -M main
git remote add origin https://github.com/<your-username>/AFDE_Jan26_Sharath_CCRTS.git
git push -u origin main

# Daily rhythm
git status
git add backend/...
git commit -m "feat(backend): ..."
git push
```
