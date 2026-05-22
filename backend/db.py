"""
db.py
-----
SQLAlchemy engine + session factory + Base for ORM models.

NOTE: This module is intentionally named `db.py` (not `database.py`)
because the repo has a top-level `database/` folder for SQL schema.
Naming the module `database.py` would shadow that directory on imports.
"""
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# SQLite database lives at backend/ccrts.db.  Using an absolute path
# guarantees uvicorn (no matter the cwd) opens the same file.
BACKEND_DIR = Path(__file__).resolve().parent
DB_PATH = BACKEND_DIR / "ccrts.db"
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

# check_same_thread=False is required for SQLite + FastAPI's threadpool.
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    future=True,
)

SessionLocal = sessionmaker(
    autocommit=False, autoflush=False, bind=engine, future=True
)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""

    pass


def get_db():
    """FastAPI dependency that yields a DB session and closes it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
