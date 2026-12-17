"""Route Planning REST API routes."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.route import (
    RouteComparisonItem,
    RouteCreate,
    RouteOptimizationResult,
    RouteResponse,
)
from app.services.route_service import (
    compare_routes,
    create_route,
    get_route,
    list_routes,
    optimize_existing_route,
)

router = APIRouter(prefix="/routes")


@router.get("/compare", response_model=list[RouteComparisonItem])
def get_route_comparison(
    ids: str = Query(description="Comma-separated route IDs"),
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> list[RouteComparisonItem]:
    route_ids = [item.strip() for item in ids.split(",") if item.strip()]
    return compare_routes(db, organization_id=current_user.organization_id, route_ids=route_ids)


@router.get("", response_model=PaginatedResponse[RouteResponse])
def get_routes(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RouteResponse]:
    rows, meta = list_routes(db, organization_id=current_user.organization_id, pagination=pagination)
    return PaginatedResponse[RouteResponse](
        items=[RouteResponse.model_validate(r) for r in rows],
        meta=meta,
    )


@router.post("", response_model=RouteResponse, status_code=status.HTTP_201_CREATED)
def post_route(
    payload: RouteCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> RouteResponse:
    return create_route(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/{route_id}", response_model=RouteResponse)
def get_route_detail(
    route_id: str,
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> RouteResponse:
    return get_route(db, organization_id=current_user.organization_id, route_id=route_id)


@router.post("/{route_id}/optimize", response_model=RouteOptimizationResult)
def post_optimize_route(
    route_id: str,
    rate_per_km: Decimal | None = Query(default=None, ge=0),
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> RouteOptimizationResult:
    return optimize_existing_route(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        route_id=route_id,
        rate_per_km=rate_per_km,
    )
