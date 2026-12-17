"""Logistics Analytics and Dashboard REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.logistics_analytics import (
    LogisticsDashboardResponse,
    TransportationAnalyticsResponse,
)
from app.services.logistics_analytics_service import (
    get_logistics_dashboard,
    get_transportation_analytics,
)

router = APIRouter(prefix="/logistics")


@router.get("/analytics", response_model=TransportationAnalyticsResponse)
def get_logistics_analytics(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> TransportationAnalyticsResponse:
    return get_transportation_analytics(db, organization_id=current_user.organization_id)


@router.get("/dashboard", response_model=LogisticsDashboardResponse)
def get_dashboard(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> LogisticsDashboardResponse:
    return get_logistics_dashboard(db, organization_id=current_user.organization_id)
