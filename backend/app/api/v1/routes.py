"""Route Planning REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.route import RouteCreate, RouteResponse
from app.services.route_service import create_route, get_route, list_routes

router = APIRouter(prefix="/routes")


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
