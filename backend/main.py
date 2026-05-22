"""
main.py
-------
FastAPI app for CCRTS.

Run from the repo root:

    py -m uvicorn backend.main:app --reload

The app:
  - creates tables (`Base.metadata.create_all`) on startup
  - idempotently seeds demo data on first run
  - mounts CORS for Vite (5173) and CRA (3000)
  - returns a uniform validation error shape
  - mounts auth, users, categories, complaints, notifications, dashboard, search
"""
from __future__ import annotations

import logging
import traceback

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from . import models  # noqa: F401 -- ensures models are imported for create_all
from . import seed
from .db import Base, SessionLocal, engine
from .routers import (
    analytics as analytics_router,
    auth as auth_router,
    categories as categories_router,
    complaints as complaints_router,
    dashboard as dashboard_router,
    notifications as notifications_router,
    search as search_router,
)

logger = logging.getLogger("ccrts")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(
    title="Customer Complaint & Resolution Tracking System",
    version="1.0.0",
    description=(
        "REST API for CCRTS -- registration, assignment, workflow, SLA, "
        "escalation, attachments, notifications, dashboards, and feedback."
    ),
)

# ---------------------------------------------------------------------------
# CORS -- Vite (5173) and CRA (3000) for local dev
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Startup: tables + seed
# ---------------------------------------------------------------------------

@app.on_event("startup")
def _on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if seed.run(db):
            logger.info("Database was empty -- seeded with demo data.")
        else:
            logger.info("Database already populated; skipping seed.")
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Uniform validation errors
# ---------------------------------------------------------------------------

@app.exception_handler(RequestValidationError)
async def _validation_handler(request: Request, exc: RequestValidationError):
    """
    Return a friendlier shape than FastAPI's default 422 payload:

        {
          "detail": "Validation failed",
          "errors": [
            {"field": "body.email", "message": "value is not a valid email address"},
            ...
          ]
        }
    """
    errs: list[dict[str, str]] = []
    for e in exc.errors():
        loc = ".".join(str(p) for p in e.get("loc", []) if p != "body" or len(e.get("loc", [])) == 1)
        if not loc:
            loc = ".".join(str(p) for p in e.get("loc", []))
        errs.append({"field": loc, "message": e.get("msg", "invalid")})
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Validation failed", "errors": errs},
    )


@app.exception_handler(IntegrityError)
async def _integrity_handler(request: Request, exc: IntegrityError):
    logger.warning("IntegrityError: %s", exc.orig)
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "Database integrity error", "errors": [{"field": "", "message": str(exc.orig)}]},
    )


@app.exception_handler(SQLAlchemyError)
async def _sqla_handler(request: Request, exc: SQLAlchemyError):
    logger.error("SQLAlchemyError: %s\n%s", exc, traceback.format_exc())
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Database error", "errors": [{"field": "", "message": str(exc)}]},
    )


# ---------------------------------------------------------------------------
# Root + health
# ---------------------------------------------------------------------------

@app.get("/", tags=["meta"])
def root():
    return {
        "name": "CCRTS API",
        "version": app.version,
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health",
    }


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(auth_router.router)
app.include_router(auth_router.users_router)
app.include_router(categories_router.router)
app.include_router(complaints_router.router)
app.include_router(notifications_router.router)
app.include_router(dashboard_router.router)
app.include_router(search_router.router)
app.include_router(analytics_router.router)
