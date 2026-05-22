"""
etl/transform.py
----------------
Transform stage: clean and normalize the raw complaints DataFrame, then
produce four aggregate DataFrames the load stage will persist.

Cleaning rules applied here:
    - strip whitespace from text columns
    - normalize priority:   low/medium/high/critical  (urgent -> critical, med -> medium)
    - normalize status:     open/assigned/in_progress/pending_customer/escalated/resolved/closed
                            (spaces/hyphens collapse to underscores; case folded)
    - normalize email:      lowercase, trimmed
    - parse created_at / resolved_at to datetimes
    - default missing/negative sla_hours from priority
    - derive resolution_hours = (resolved_at - created_at) in hours
    - derive sla_due_at = created_at + sla_hours
    - derive sla_breach (bool): resolved_at after sla_due_at, OR still
                                 active and now() > sla_due_at
    - derive resolution_bucket: "<24h", "24-48h", "48-72h", ">72h", "unresolved"

The four reporting DataFrames produced:
    1. sla_breach_daily        -- daily counts, total vs breach
    2. category_summary        -- per category: total, resolved, sla_breaches, avg_resolution_hours
    3. resolution_trend        -- month x priority: avg resolution hours + count
    4. agent_performance       -- per agent: assigned, resolved, breached, avg_resolution_hours, avg_rating
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import NamedTuple

import numpy as np
import pandas as pd

logger = logging.getLogger("ccrts.etl.transform")


# ---- canonical vocabularies ----
PRIORITY_ALIASES = {
    "low": "low", "lo": "low",
    "medium": "medium", "med": "medium", "mid": "medium",
    "high": "high", "hi": "high",
    "critical": "critical", "urgent": "critical", "crit": "critical",
}
STATUS_ALIASES = {
    "open": "open",
    "assigned": "assigned",
    "in_progress": "in_progress",
    "pending_customer": "pending_customer",
    "pending": "pending_customer",
    "escalated": "escalated",
    "resolved": "resolved",
    "closed": "closed",
}
SLA_HOURS = {"low": 72, "medium": 48, "high": 24, "critical": 4}


def _norm_priority(value: str) -> str:
    v = (value or "").strip().lower()
    return PRIORITY_ALIASES.get(v, v if v in SLA_HOURS else "medium")


def _norm_status(value: str) -> str:
    v = (value or "").strip().lower().replace(" ", "_").replace("-", "_")
    return STATUS_ALIASES.get(v, v if v in STATUS_ALIASES.values() else "open")


def _resolution_bucket(hours: float | None) -> str:
    if hours is None or pd.isna(hours):
        return "unresolved"
    if hours < 24:
        return "<24h"
    if hours < 48:
        return "24-48h"
    if hours < 72:
        return "48-72h"
    return ">72h"


class Outputs(NamedTuple):
    fact: pd.DataFrame
    sla_breach_daily: pd.DataFrame
    category_summary: pd.DataFrame
    resolution_trend: pd.DataFrame
    agent_performance: pd.DataFrame


def transform(raw: pd.DataFrame, *, now: datetime | None = None) -> Outputs:
    """Run all cleaning + aggregation steps. Returns 5 DataFrames."""
    if now is None:
        now = datetime.now(timezone.utc).replace(tzinfo=None)

    df = raw.copy()

    # --- column-level cleaning ------------------------------------------------
    for col in ("complaint_id", "customer_name", "category", "subject",
                "channel", "assigned_agent_name"):
        df[col] = df[col].fillna("").astype(str).str.strip()

    df["customer_email"] = df["customer_email"].fillna("").astype(str).str.strip().str.lower()

    df["priority"] = df["priority"].fillna("").astype(str).apply(_norm_priority)
    df["status"]   = df["status"].fillna("").astype(str).apply(_norm_status)

    df["created_at"]  = pd.to_datetime(df["created_at"], errors="coerce")
    df["resolved_at"] = pd.to_datetime(df["resolved_at"], errors="coerce")

    df["sla_hours"] = pd.to_numeric(df["sla_hours"], errors="coerce")
    # Replace missing OR non-positive SLA values with the priority default
    bad_sla_mask = df["sla_hours"].isna() | (df["sla_hours"] <= 0)
    df.loc[bad_sla_mask, "sla_hours"] = df.loc[bad_sla_mask, "priority"].map(SLA_HOURS)

    df["satisfaction_rating"] = pd.to_numeric(df["satisfaction_rating"], errors="coerce")
    df["assigned_agent_id"]   = pd.to_numeric(df["assigned_agent_id"], errors="coerce").astype("Int64")

    # Drop rows we can't make sense of (no created_at)
    before = len(df)
    df = df[df["created_at"].notna()].copy()
    dropped = before - len(df)
    if dropped:
        logger.warning("TRANSFORM: dropped %d rows with invalid created_at", dropped)

    # --- derived columns ------------------------------------------------------
    df["sla_due_at"] = df["created_at"] + pd.to_timedelta(df["sla_hours"], unit="h")
    df["resolution_hours"] = np.where(
        df["resolved_at"].notna(),
        (df["resolved_at"] - df["created_at"]).dt.total_seconds() / 3600.0,
        np.nan,
    )
    df["resolution_hours"] = df["resolution_hours"].round(2)
    df["resolution_bucket"] = df["resolution_hours"].apply(_resolution_bucket)

    # SLA breach: resolved past due, OR still active past due
    resolved_mask = df["status"].isin(["resolved", "closed"])
    df["sla_breach"] = np.where(
        resolved_mask,
        df["resolved_at"] > df["sla_due_at"],
        (~resolved_mask) & (now > df["sla_due_at"]),
    )

    logger.info(
        "TRANSFORM: %d rows survived cleaning (dropped %d). breach rate %.1f%%",
        len(df), dropped, 100.0 * df["sla_breach"].mean() if len(df) else 0.0,
    )

    # ---- aggregate DataFrames ------------------------------------------------
    fact = df[[
        "complaint_id", "customer_name", "customer_email",
        "category", "priority", "status", "subject", "channel",
        "created_at", "resolved_at", "sla_due_at",
        "sla_hours", "resolution_hours", "resolution_bucket",
        "assigned_agent_id", "assigned_agent_name",
        "satisfaction_rating", "sla_breach",
    ]].rename(columns={"complaint_id": "external_id"}).reset_index(drop=True)

    # 1) SLA breach by day
    by_day = (
        df.assign(day=df["created_at"].dt.floor("D"))
          .groupby("day")
          .agg(total=("external_id" if False else "complaint_id", "count"),
               breaches=("sla_breach", "sum"))
          .reset_index()
          .rename(columns={"day": "bucket_date"})
    )
    by_day["bucket_date"] = by_day["bucket_date"].dt.strftime("%Y-%m-%d")

    # 2) Category summary
    cat = (
        df.groupby("category")
          .agg(total=("complaint_id", "count"),
               resolved=("status", lambda s: s.isin(["resolved", "closed"]).sum()),
               breaches=("sla_breach", "sum"),
               avg_resolution_hours=("resolution_hours", "mean"),
               avg_rating=("satisfaction_rating", "mean"))
          .reset_index()
    )
    cat["avg_resolution_hours"] = cat["avg_resolution_hours"].round(2)
    cat["avg_rating"] = cat["avg_rating"].round(2)
    cat = cat.sort_values("total", ascending=False).reset_index(drop=True)

    # 3) Monthly resolution trend per priority
    trend = (
        df.dropna(subset=["resolution_hours"])
          .assign(month=df["created_at"].dt.to_period("M").astype(str))
          .groupby(["month", "priority"])
          .agg(avg_resolution_hours=("resolution_hours", "mean"),
               complaints=("complaint_id", "count"))
          .reset_index()
    )
    trend["avg_resolution_hours"] = trend["avg_resolution_hours"].round(2)
    trend = trend.sort_values(["month", "priority"]).reset_index(drop=True)

    # 4) Agent performance
    agents_df = df[df["assigned_agent_id"].notna()].copy()
    agents = (
        agents_df.groupby(["assigned_agent_id", "assigned_agent_name"])
                 .agg(assigned=("complaint_id", "count"),
                      resolved=("status", lambda s: s.isin(["resolved", "closed"]).sum()),
                      breached=("sla_breach", "sum"),
                      avg_resolution_hours=("resolution_hours", "mean"),
                      avg_rating=("satisfaction_rating", "mean"))
                 .reset_index()
                 .rename(columns={
                     "assigned_agent_id": "agent_id",
                     "assigned_agent_name": "agent_name",
                 })
    )
    agents["avg_resolution_hours"] = agents["avg_resolution_hours"].round(2)
    agents["avg_rating"] = agents["avg_rating"].round(2)
    agents = agents.sort_values("resolved", ascending=False).reset_index(drop=True)

    return Outputs(
        fact=fact,
        sla_breach_daily=by_day,
        category_summary=cat,
        resolution_trend=trend,
        agent_performance=agents,
    )
