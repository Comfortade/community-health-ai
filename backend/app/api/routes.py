"""Versioned API routes."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.status import HealthResponse, StatusResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Return a lightweight liveness response without touching the database."""
    return HealthResponse(status="ok")


@router.get("/api/v1/status", response_model=StatusResponse, tags=["status"])
def application_status() -> StatusResponse:
    """Expose non-sensitive application configuration for local verification."""
    settings = get_settings()
    return StatusResponse(
        status="ok",
        app_name=settings.app_name,
        environment=settings.app_env,
        version="0.1.0",
        database_configured=bool(settings.database_url),
    )
