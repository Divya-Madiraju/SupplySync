"""Health and readiness endpoints for container orchestration and monitoring."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.cache import get_cache
from app.core.config import get_settings
from app.core.database import check_database_health, get_db

router = APIRouter()


@router.get("/health", status_code=status.HTTP_200_OK)
def liveness_check() -> dict[str, str]:
    """Lightweight liveness probe confirming the API process is responsive."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)) -> JSONResponse:
    """Readiness probe verifying database connectivity and cache availability."""
    settings = get_settings()
    db_ok = check_database_health(db)
    cache_ok = get_cache(settings).ping()
    overall = "ready" if db_ok else "degraded"
    http_status = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=http_status,
        content={
            "status": overall,
            "checks": {
                "database": "up" if db_ok else "down",
                "cache": "up" if cache_ok else "fallback_in_memory",
            },
            "environment": settings.environment,
        },
    )
