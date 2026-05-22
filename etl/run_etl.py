"""
etl/run_etl.py
--------------
ETL orchestrator with a small CLI.

Usage:
    # Default dataset path
    py -m etl.run_etl

    # Explicit dataset
    py -m etl.run_etl --csv datasets/complaints_dataset.csv

    # Verbose logging
    py -m etl.run_etl -v

Returns exit code 0 on success, 1 on failure.
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .extract import extract
from .load import load
from .transform import transform

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = REPO_ROOT / "datasets" / "complaints_dataset.csv"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run the CCRTS analytics ETL pipeline.")
    ap.add_argument("--csv", "--source", default=str(DEFAULT_DATASET),
                    help="Path to the complaints dataset (CSV or XLSX).")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    log = logging.getLogger("ccrts.etl")

    log.info("=" * 60)
    log.info("CCRTS ETL pipeline starting")
    log.info("Source: %s", args.csv)
    log.info("=" * 60)

    try:
        raw = extract(args.csv)
        outputs = transform(raw)
        summary = load(outputs, source=str(args.csv))
    except Exception as exc:
        log.exception("ETL failed: %s", exc)
        return 1

    log.info("=" * 60)
    log.info("ETL complete: %d rows loaded (run #%d)",
             summary["rows_loaded"], summary["etl_run_id"])
    log.info("  fact rows          %d", len(outputs.fact))
    log.info("  sla_breach_daily   %d", len(outputs.sla_breach_daily))
    log.info("  category_summary   %d", len(outputs.category_summary))
    log.info("  resolution_trend   %d", len(outputs.resolution_trend))
    log.info("  agent_performance  %d", len(outputs.agent_performance))
    log.info("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
