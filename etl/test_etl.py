"""
etl/test_etl.py
---------------
Smoke test for the Phase 2 ETL pipeline.

Runs the full extract -> transform -> load chain against the bundled
dataset and asserts:
  - extract returns >= 200 rows with the expected columns
  - transform normalizes priorities to {low,medium,high,critical} and
    status to the canonical seven values
  - transform computes sla_breach as a boolean dtype
  - load populates all five analytics tables and records a successful
    row in etl_runs

Run from the repo root:
    py -m etl.test_etl
"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET = REPO_ROOT / "datasets" / "complaints_dataset.csv"

# Ensure repo root on sys.path when invoked as a script
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from etl.extract import extract           # noqa: E402
from etl.transform import transform       # noqa: E402
from etl.load import load                 # noqa: E402
from backend import models                # noqa: E402
from backend.db import Base, SessionLocal, engine  # noqa: E402


PRIORITY_CANON = {"low", "medium", "high", "critical"}
STATUS_CANON = {
    "open", "assigned", "in_progress", "pending_customer",
    "escalated", "resolved", "closed",
}


_passes = 0
_fails = 0


def check(label: str, condition: bool, detail: str = "") -> None:
    global _passes, _fails
    if condition:
        _passes += 1
        print(f"  PASS  {label}")
    else:
        _fails += 1
        print(f"  FAIL  {label}   {detail}")


def main() -> int:
    print("=" * 60)
    print("CCRTS ETL smoke test")
    print(f"Dataset: {DATASET}")
    print("=" * 60)

    # ---- EXTRACT ----
    print("\n[extract]")
    check("dataset exists", DATASET.exists(), str(DATASET))
    raw = extract(str(DATASET))
    check("extract returns DataFrame", hasattr(raw, "columns"))
    check("extract has >= 200 rows", len(raw) >= 200, f"got {len(raw)}")
    for col in ("priority", "status", "category", "created_at"):
        check(f"extract has column '{col}'", col in raw.columns)

    # ---- TRANSFORM ----
    print("\n[transform]")
    out = transform(raw)
    check("transform.fact non-empty", len(out.fact) > 0)
    check("transform.sla_breach_daily non-empty", len(out.sla_breach_daily) > 0)
    check("transform.category_summary non-empty", len(out.category_summary) > 0)
    check("transform.resolution_trend non-empty", len(out.resolution_trend) > 0)
    check("transform.agent_performance non-empty", len(out.agent_performance) > 0)

    bad_prio = set(out.fact["priority"].unique()) - PRIORITY_CANON
    check("priority normalized to canonical 4", not bad_prio,
          f"unexpected: {bad_prio}")
    bad_status = set(out.fact["status"].unique()) - STATUS_CANON
    check("status normalized to canonical 7", not bad_status,
          f"unexpected: {bad_status}")

    # sla_breach must be boolean-ish
    breach_vals = set(out.fact["sla_breach"].unique().tolist())
    check("sla_breach is boolean-like", breach_vals.issubset({True, False, 0, 1}),
          f"values: {breach_vals}")

    # sla_due_at must always exist
    check("every fact row has sla_due_at",
          out.fact["sla_due_at"].notna().all())

    # ---- LOAD ----
    print("\n[load]")
    Base.metadata.create_all(bind=engine)
    summary = load(out, source=str(DATASET))
    check("load returned summary dict", isinstance(summary, dict))
    check("load reports rows_loaded > 0", summary.get("rows_loaded", 0) > 0)
    check("load returned an etl_run_id", bool(summary.get("etl_run_id")))

    # Verify analytics tables in the DB
    db = SessionLocal()
    try:
        fact_count    = db.scalar(select(models.AnalyticsComplaintFact.id).limit(1))
        sla_count     = db.scalar(select(models.AnalyticsSLABreachDaily.id).limit(1))
        cat_count     = db.scalar(select(models.AnalyticsCategorySummary.id).limit(1))
        trend_count   = db.scalar(select(models.AnalyticsResolutionTrend.id).limit(1))
        agent_count   = db.scalar(select(models.AnalyticsAgentPerformance.id).limit(1))
        check("analytics_complaints_fact has rows", fact_count is not None)
        check("analytics_sla_breach_daily has rows", sla_count is not None)
        check("analytics_category_summary has rows", cat_count is not None)
        check("analytics_resolution_trend has rows", trend_count is not None)
        check("analytics_agent_performance has rows", agent_count is not None)

        run = db.get(models.ETLRun, summary["etl_run_id"])
        check("etl_runs row exists", run is not None)
        if run is not None:
            check("etl_runs.status == 'success'", run.status == "success",
                  f"got '{run.status}'")
            check("etl_runs.rows_loaded matches summary",
                  run.rows_loaded == summary["rows_loaded"],
                  f"{run.rows_loaded} vs {summary['rows_loaded']}")
    finally:
        db.close()

    print("\n" + "=" * 60)
    print(f"  Passed: {_passes}")
    print(f"  Failed: {_fails}")
    print("=" * 60)
    return 0 if _fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
