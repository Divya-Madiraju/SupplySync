"""Transportation provider and contract REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.transportation import (
    TransportContractCreate,
    TransportContractResponse,
    TransporterCreate,
    TransporterPerformanceReport,
    TransporterResponse,
    TransporterUpdate,
)
from app.services.transportation_service import (
    create_transport_contract,
    create_transporter,
    get_transporter,
    get_transporter_performance_report,
    list_transporters,
    update_transporter,
)

router = APIRouter(prefix="/transportation")


@router.get("/transporters", response_model=PaginatedResponse[TransporterResponse])
def get_transporters(
    search: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TransporterResponse]:
    rows, meta = list_transporters(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        search=search,
    )
    return PaginatedResponse[TransporterResponse](
        items=[TransporterResponse.model_validate(t) for t in rows],
        meta=meta,
    )


@router.post("/transporters", response_model=TransporterResponse, status_code=status.HTTP_201_CREATED)
def post_transporter(
    payload: TransporterCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> TransporterResponse:
    return create_transporter(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/transporters/{transporter_id}", response_model=TransporterResponse)
def get_transporter_detail(
    transporter_id: str,
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> TransporterResponse:
    return get_transporter(
        db,
        organization_id=current_user.organization_id,
        transporter_id=transporter_id,
    )


@router.patch("/transporters/{transporter_id}", response_model=TransporterResponse)
def patch_transporter(
    transporter_id: str,
    payload: TransporterUpdate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> TransporterResponse:
    return update_transporter(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        transporter_id=transporter_id,
        payload=payload,
    )


@router.post("/transporters/{transporter_id}/contracts", response_model=TransportContractResponse, status_code=status.HTTP_201_CREATED)
def post_transporter_contract(
    transporter_id: str,
    payload: TransportContractCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> TransportContractResponse:
    return create_transport_contract(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        transporter_id=transporter_id,
        payload=payload,
    )


@router.get("/transporters/{transporter_id}/performance", response_model=TransporterPerformanceReport)
def get_transporter_performance(
    transporter_id: str,
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> TransporterPerformanceReport:
    return get_transporter_performance_report(
        db,
        organization_id=current_user.organization_id,
        transporter_id=transporter_id,
    )
