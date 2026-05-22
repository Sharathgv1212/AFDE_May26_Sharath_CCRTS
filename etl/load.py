"""
etl/load.py
-----------
Load stage: truncate the analytics tables and bulk-insert the cleaned
data from the transform stage. Uses the same SQLAlchemy engine as the
operational app so analytics live alongside the operational tables in
backend/ccrts.db.

We use TRUNCATE-AND-LOAD here (clean slate every run) because the source
dataset is treated as the authoritative snapshot. For incremental loads
we'd switch to an upsert pattern keyed on external_id.

This module also records a row in `etl_runs` describing what happened.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

# Import via the backend package so we reuse the operational engine + models
from backend import models  # noqa: F401
from backend.db import Base, SessionLocal, engine

logger = logging.getLogger("ccrts.etl.load")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _df_to_dicts(df, dt_cols=()):
    """Convert a DataFrame to a list of dicts, formatting datetime cols as
    ISO strings (SQLite stores them as TEXT)."""
    out = df.to_dict(orient="records")
    for row in out:
        for col in dt_cols:
            v = row.get(col)
            if v is None:
                continue
            # pandas Timestamp / NaT handling
            try:
                if str(v) == "NaT" or v is None:
                    row[col] = None
                else:
                    row[col] = v.to_pydatetime() if hasattr(v, "to_pydatetime") else v
            except Exception:
                row[col] = None
        # Convert NaN to None
        for k, v in list(row.items()):
            try:
                import math
                if isinstance(v, float) and math.isnan(v):
                    row[k] = None
            except Exception:
                pass
    return out


def load(outputs, *, source: str, db: Session | None = None) -> dict:
    """Persist outputs and write an etl_runs entry. Returns a summary dict."""
    started = _utcnow()
    own_session = db is None
    if own_session:
        Base.metadata.create_all(bind=engine)  # ensures analytics tables exist
        db = SessionLocal()

    try:
        # Truncate analytics tables (in dependency order)
        db.execute(delete(models.AnalyticsAgentPerformance))
        db.execute(delete(models.AnalyticsResolutionTrend))
        db.execute(delete(models.AnalyticsCategorySummary))
        db.execute(delete(models.AnalyticsSLABreachDaily))
        db.execute(delete(models.AnalyticsComplaintFact))

        # Fact table
        fact_rows = _df_to_dicts(
            outputs.fact,
            dt_cols=("created_at", "resolved_at", "sla_due_at"),
        )
        if fact_rows:
            db.bulk_insert_mappings(models.AnalyticsComplaintFact, fact_rows)

        # Daily SLA breaches
        sla_rows = _df_to_dicts(outputs.sla_breach_daily)
        for r in sla_rows:
            r["breaches"] = int(r.get("breaches") or 0)
            r["total"]    = int(r.get("total") or 0)
        if sla_rows:
            db.bulk_insert_mappings(models.AnalyticsSLABreachDaily, sla_rows)

        # Category summary
        cat_rows = _df_to_dicts(outputs.category_summary)
        for r in cat_rows:
            r["resolved"] = int(r.get("resolved") or 0)
            r["breaches"] = int(r.get("breaches") or 0)
            r["total"]    = int(r.get("total") or 0)
        if cat_rows:
            db.bulk_insert_mappings(models.AnalyticsCategorySummary, cat_rows)

        # Resolution trend
        trend_rows = _df_to_dicts(outputs.resolution_trend)
        if trend_rows:
            db.bulk_insert_mappings(models.AnalyticsResolutionTrend, trend_rows)

        # Agent performance
        ap_rows = _df_to_dicts(outputs.agent_performance)
        for r in ap_rows:
            # Cast Int64 to plain int for SQLite
            if r.get("agent_id") is not None:
                try:
                    r["agent_id"] = int(r["agent_id"])
                except Exception:
                    r["agent_id"] = None
            r["assigned"] = int(r.get("assigned") or 0)
            r["resolved"] = int(r.get("resolved") or 0)
            r["breached"] = int(r.get("breached") or 0)
        if ap_rows:
            db.bulk_insert_mappings(models.AnalyticsAgentPerformance, ap_rows)

        finished = _utcnow()
        run_row = models.ETLRun(
            source=source,
            started_at=started,
            finished_at=finished,
            rows_extracted=len(outputs.fact),
            rows_loaded=len(outputs.fact),
            status="success",
            message=(
                f"facts={len(outputs.fact)} "
                f"sla_days={len(outputs.sla_breach_daily)} "
                f"categories={len(outputs.category_summary)} "
                f"trend_rows={len(outputs.resolution_trend)} "
                f"agents={len(outputs.agent_performance)}"
            ),
        )
        db.add(run_row)
        db.commit()

        logger.info("LOAD: wrote %d facts + aggregates in %.2fs",
                    len(outputs.fact), (finished - started).total_seconds())

        return {
            "rows_loaded": len(outputs.fact),
            "started_at": started,
            "finished_at": finished,
            "etl_run_id": run_row.id,
        }
    except Exception as exc:
        db.rollback()
        # Record the failure
        finished = _utcnow()
        run_row = models.ETLRun(
            source=source,
            started_at=started,
            finished_at=finished,
            rows_extracted=len(outputs.fact) if outputs is not None else 0,
            rows_loaded=0,
            status="failed",
            message=str(exc)[:500],
        )
        try:
            db.add(run_row)
            db.commit()
        except Exception:
            pass
        raise
    finally:
        if own_session:
            db.close()
