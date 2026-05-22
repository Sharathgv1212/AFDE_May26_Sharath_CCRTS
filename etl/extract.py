"""
etl/extract.py
--------------
Extract stage: read the raw complaints dataset into a Pandas DataFrame.

We accept either a CSV or an Excel (.xlsx) file. The decision is based on
the file extension. Any parsing errors propagate so the orchestrator can
mark the ETL run as failed.

This module deliberately does NO cleaning -- the goal is to capture the
raw data exactly as it arrives, so the transform stage has something
realistic to work on.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger("ccrts.etl.extract")

# Columns we expect to find in the raw dataset.  Extra columns are ignored
# downstream; missing columns trigger a clear error here.
EXPECTED_COLUMNS = {
    "complaint_id", "customer_name", "customer_email",
    "category", "priority", "status",
    "subject", "channel",
    "created_at", "resolved_at", "sla_hours",
    "assigned_agent_id", "assigned_agent_name",
    "satisfaction_rating",
}


def extract(source_path: str | Path) -> pd.DataFrame:
    """Read the raw complaints dataset.  Returns a DataFrame in source order."""
    path = Path(source_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    elif suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(path, dtype=str)
    else:
        raise ValueError(f"Unsupported dataset format: {suffix}. Use .csv or .xlsx.")

    missing = EXPECTED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing)}")

    logger.info("EXTRACT: read %d rows from %s", len(df), path.name)
    return df
