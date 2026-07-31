"""Root and health-check endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.schemas import HealthResponse, StatusResponse

router = APIRouter(tags=["health"])


@router.get("/", response_model=StatusResponse, summary="Service status")
def read_root() -> StatusResponse:
    """Return a minimal liveness payload."""
    return StatusResponse(status="running")


@router.get("/health", response_model=HealthResponse, summary="Health check")
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Report app metadata plus a live database connectivity check."""
    try:
        db.execute(text("SELECT 1"))
        database_status = "connected"
    except Exception:
        database_status = "disconnected"

    return HealthResponse(
        status="ok",
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        database=database_status,
    )
