"""Root and health-check endpoints."""

import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.schemas import HealthResponse, StatusResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get(
    "/",
    response_model=StatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Service status",
    description=(
        "Minimal liveness probe. Answers as long as the process is serving "
        "requests and performs no I/O, so it stays fast and never fails "
        "because of a downstream dependency."
    ),
    response_description="The service is running.",
)
def read_root() -> StatusResponse:
    """Return a minimal liveness payload."""
    return StatusResponse(status="running")


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health check",
    description=(
        "Readiness probe. Reports the running version and environment, and "
        "issues a live `SELECT 1` against PostgreSQL.\n\n"
        "Always returns **200**; the `database` field carries the verdict "
        "(`connected` or `disconnected`) so a monitor can distinguish "
        "'the app is down' from 'the app is up but its database is not'."
    ),
    response_description="Application metadata and database connectivity.",
)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Report app metadata plus a live database connectivity check."""
    # Deliberately swallows the error: this endpoint's job is to *report*
    # database state, so a failure here is a datapoint, not a 503. The global
    # database handler must not intercept it.
    try:
        db.execute(text("SELECT 1"))
        database_status = "connected"
    except Exception as exc:
        logger.warning("Health check could not reach the database: %s", exc)
        database_status = "disconnected"

    return HealthResponse(
        status="ok",
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        database=database_status,
    )
