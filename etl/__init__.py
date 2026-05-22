"""
ETL package for CCRTS Phase 2.

Pipeline stages:
    extract.py    -- read raw complaint CSV via pandas
    transform.py  -- clean and normalize fields, derive analytics columns
    load.py       -- write transformed data + aggregates into analytics tables
    run_etl.py    -- orchestrator with a small CLI
"""
