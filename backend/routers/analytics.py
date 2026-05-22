"""
/analytics endpoints -- read the ETL output tables.

All endpoints require supervisor or admin. The /refresh endpoint runs
the ETL pipeline in-process (synchronous, since the dataset is small);
in production this would be queued to a worker.
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..security import require_roles

logger = logging.getLogger("ccrts.analytics")

router = APIRouter(prefix="/analytics", tags=["analytics"])

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DATASET = REPO_ROOT / "datasets" / "complaints_dataset.csv"


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

@router.get("/summary", response_model=schemas.AnalyticsSummary)
def summary(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("supervisor", "admin")),
):
    fact_rows = db.query(func.count(models.AnalyticsComplaintFact.id)).scalar() or 0
    breaches = (
        db.query(func.count(models.AnalyticsComplaintFact.id))
        .filter(models.AnalyticsComplaintFact.sla_breach == True)  # noqa: E712
        .scalar()
        or 0
    )
    avg_res = (
        db.query(func.avg(models.AnalyticsComplaintFact.resolution_hours))
        .filter(models.AnalyticsComplaintFact.resolution_hours.isnot(None))
        .scalar()
    )
    avg_rating = (
        db.query(func.avg(models.AnalyticsComplaintFact.satisfaction_rating))
        .filter(models.AnalyticsComplaintFact.satisfaction_rating.isnot(None))
        .scalar()
    )
    categories = (
        db.query(func.count(func.distinct(models.AnalyticsComplaintFact.category))).scalar()
        or 0
    )
    last = (
        db.query(models.ETLRun)
        .order_by(desc(models.ETLRun.started_at))
        .first()
    )

    breach_rate = (100.0 * breaches / fact_rows) if fact_rows else 0.0
    return schemas.AnalyticsSummary(
        fact_rows=fact_rows,
        sla_breaches=breaches,
        breach_rate_pct=round(breach_rate, 2),
        avg_resolution_hours=round(avg_res, 2) if avg_res is not None else None,
        avg_satisfaction=round(avg_rating, 2) if avg_rating is not None else None,
        categories=categories,
        last_run=last,
    )


# ---------------------------------------------------------------------------
# Tabular outputs
# ---------------------------------------------------------------------------

@router.get("/sla-breaches", response_model=list[schemas.SLABreachDailyOut])
def sla_breaches(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("supervisor", "admin")),
):
    return (
        db.query(models.AnalyticsSLABreachDaily)
        .order_by(models.AnalyticsSLABreachDaily.bucket_date)
        .all()
    )


@router.get("/category-trends", response_model=list[schemas.CategorySummaryOut])
def category_trends(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("supervisor", "admin")),
):
    return (
        db.query(models.AnalyticsCategorySummary)
        .order_by(models.AnalyticsCategorySummary.total.desc())
        .all()
    )


@router.get("/resolution-trends", response_model=list[schemas.ResolutionTrendOut])
def resolution_trends(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("supervisor", "admin")),
):
    return (
        db.query(models.AnalyticsResolutionTrend)
        .order_by(
            models.AnalyticsResolutionTrend.month,
            models.AnalyticsResolutionTrend.priority,
        )
        .all()
    )


@router.get("/agent-performance", response_model=list[schemas.AgentPerformanceAnalyticsOut])
def agent_performance(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("supervisor", "admin")),
):
    return (
        db.query(models.AnalyticsAgentPerformance)
        .order_by(models.AnalyticsAgentPerformance.resolved.desc())
        .all()
    )


@router.get("/runs", response_model=list[schemas.ETLRunOut])
def list_runs(
    limit: int = 20,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("supervisor", "admin")),
):
    return (
        db.query(models.ETLRun)
        .order_by(desc(models.ETLRun.started_at))
        .limit(min(limit, 100))
        .all()
    )


# ---------------------------------------------------------------------------
# Refresh: run the ETL pipeline on-demand
# ---------------------------------------------------------------------------

@router.post("/refresh", response_model=schemas.ETLRefreshResult)
def refresh(
    source: str | None = None,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("supervisor", "admin")),
):
    """Run the ETL pipeline using either the provided source path or the
    default dataset at `datasets/complaints_dataset.csv`."""
    # Local import: avoid circulars and keep startup fast
    from etl.extract import extract
    from etl.load import load
    from etl.transform import transform

    src = Path(source) if source else DEFAULT_DATASET
    if not src.exists():
        raise HTTPException(status_code=404, detail=f"Dataset not found: {src}")

    try:
        raw = extract(src)
        outputs = transform(raw)
        result = load(outputs, source=str(src), db=db)
    except Exception as exc:
        logger.exception("ETL refresh failed")
        raise HTTPException(status_code=500, detail=f"ETL failed: {exc}") from exc

    return schemas.ETLRefreshResult(
        rows_loaded=result["rows_loaded"],
        started_at=result["started_at"],
        finished_at=result["finished_at"],
        etl_run_id=result["etl_run_id"],
        source=str(src),
    )
