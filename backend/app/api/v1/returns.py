"""Reverse Logistics & Returns REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.returns import ReturnAuthorizationCreate, ReturnAuthorizationResponse
from app.services.returns_service import create_rma, get_rma, list_rmas

router = APIRouter(prefix="/returns")


@router.get("/rmas", response_model=PaginatedResponse[ReturnAuthorizationResponse])
def get_rmas(
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    reason_code: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ReturnAuthorizationResponse]:
    rows, meta = list_rmas(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        search=search,
        status_filter=status_filter,
        reason_code=reason_code,
    )
    return PaginatedResponse[ReturnAuthorizationResponse](
        items=[ReturnAuthorizationResponse.model_validate(r) for r in rows],
        meta=meta,
    )


@router.post("/rmas", response_model=ReturnAuthorizationResponse, status_code=status.HTTP_201_CREATED)
def post_rma(
    payload: ReturnAuthorizationCreate,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> ReturnAuthorizationResponse:
    return create_rma(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/rmas/{rma_id}", response_model=ReturnAuthorizationResponse)
def get_rma_detail(
    rma_id: str,
    current_user: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> ReturnAuthorizationResponse:
    return get_rma(db, organization_id=current_user.organization_id, rma_id=rma_id)
