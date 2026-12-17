"""Distribution Network Management REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.network import (
    DistributionCenterCreate,
    DistributionCenterResponse,
    DistributionZoneCreate,
    DistributionZoneResponse,
    NetworkAnalyticsResponse,
    NetworkTransferCreate,
    NetworkTransferResponse,
)
from app.services.network_service import (
    create_center,
    create_transfer_plan,
    create_zone,
    dispatch_transfer_plan,
    get_network_analytics,
    list_centers,
    list_transfers,
    list_zones,
)

router = APIRouter(prefix="/network")


@router.get("/zones", response_model=list[DistributionZoneResponse])
def get_zones(
    current_user: User = Depends(require_permissions("network:read")),
    db: Session = Depends(get_db),
) -> list[DistributionZoneResponse]:
    return [
        DistributionZoneResponse.model_validate(z)
        for z in list_zones(db, organization_id=current_user.organization_id)
    ]


@router.post("/zones", response_model=DistributionZoneResponse, status_code=status.HTTP_201_CREATED)
def post_zone(
    payload: DistributionZoneCreate,
    current_user: User = Depends(require_permissions("network:write")),
    db: Session = Depends(get_db),
) -> DistributionZoneResponse:
    return create_zone(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/centers", response_model=list[DistributionCenterResponse])
def get_centers(
    current_user: User = Depends(require_permissions("network:read")),
    db: Session = Depends(get_db),
) -> list[DistributionCenterResponse]:
    return list_centers(db, organization_id=current_user.organization_id)


@router.post("/centers", response_model=DistributionCenterResponse, status_code=status.HTTP_201_CREATED)
def post_center(
    payload: DistributionCenterCreate,
    current_user: User = Depends(require_permissions("network:write")),
    db: Session = Depends(get_db),
) -> DistributionCenterResponse:
    return create_center(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/transfers", response_model=list[NetworkTransferResponse])
def get_transfers(
    current_user: User = Depends(require_permissions("network:read")),
    db: Session = Depends(get_db),
) -> list[NetworkTransferResponse]:
    return [
        NetworkTransferResponse.model_validate(t)
        for t in list_transfers(db, organization_id=current_user.organization_id)
    ]


@router.post("/transfers", response_model=NetworkTransferResponse, status_code=status.HTTP_201_CREATED)
def post_transfer(
    payload: NetworkTransferCreate,
    current_user: User = Depends(require_permissions("network:write")),
    db: Session = Depends(get_db),
) -> NetworkTransferResponse:
    return create_transfer_plan(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/transfers/{plan_id}/dispatch", response_model=NetworkTransferResponse)
def post_dispatch_transfer(
    plan_id: str,
    current_user: User = Depends(require_permissions("network:write")),
    db: Session = Depends(get_db),
) -> NetworkTransferResponse:
    return dispatch_transfer_plan(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        plan_id=plan_id,
    )


@router.get("/analytics", response_model=NetworkAnalyticsResponse)
def get_analytics(
    current_user: User = Depends(require_permissions("network:read")),
    db: Session = Depends(get_db),
) -> NetworkAnalyticsResponse:
    return get_network_analytics(db, organization_id=current_user.organization_id)
