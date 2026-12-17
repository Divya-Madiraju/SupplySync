"""Import/Export Trade & Customs REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.trade import (
    CustomsMilestoneCreate,
    InternationalSupplierSummary,
    TradeAnalyticsResponse,
    TradeShipmentCreate,
    TradeShipmentResponse,
    TradeStatusUpdate,
)
from app.services.trade_service import (
    add_customs_milestone,
    create_trade_shipment,
    get_trade_analytics,
    get_trade_shipment,
    list_international_suppliers,
    list_trade_shipments,
    update_customs_status,
)

router = APIRouter(prefix="/trade")


@router.get("/shipments", response_model=PaginatedResponse[TradeShipmentResponse])
def get_trade_shipments(
    direction: str | None = Query(default=None, pattern="^(import|export)$"),
    customs_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("trade:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TradeShipmentResponse]:
    rows, meta = list_trade_shipments(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        direction=direction,
        customs_status=customs_status,
        search=search,
    )
    return PaginatedResponse(
        items=[TradeShipmentResponse.model_validate(r) for r in rows],
        meta=meta,
    )


@router.post("/shipments", response_model=TradeShipmentResponse, status_code=status.HTTP_201_CREATED)
def post_trade_shipment(
    payload: TradeShipmentCreate,
    current_user: User = Depends(require_permissions("trade:write")),
    db: Session = Depends(get_db),
) -> TradeShipmentResponse:
    return create_trade_shipment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/shipments/{trade_id}", response_model=TradeShipmentResponse)
def get_trade_shipment_detail(
    trade_id: str,
    current_user: User = Depends(require_permissions("trade:read")),
    db: Session = Depends(get_db),
) -> TradeShipmentResponse:
    return get_trade_shipment(
        db, organization_id=current_user.organization_id, trade_id=trade_id
    )


@router.post("/shipments/{trade_id}/milestones", response_model=TradeShipmentResponse, status_code=status.HTTP_201_CREATED)
def post_trade_milestone(
    trade_id: str,
    payload: CustomsMilestoneCreate,
    current_user: User = Depends(require_permissions("trade:write")),
    db: Session = Depends(get_db),
) -> TradeShipmentResponse:
    return add_customs_milestone(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        trade_id=trade_id,
        payload=payload,
    )


@router.patch("/shipments/{trade_id}/status", response_model=TradeShipmentResponse)
def patch_trade_status(
    trade_id: str,
    payload: TradeStatusUpdate,
    current_user: User = Depends(require_permissions("trade:write")),
    db: Session = Depends(get_db),
) -> TradeShipmentResponse:
    return update_customs_status(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        trade_id=trade_id,
        payload=payload,
    )


@router.get("/imports", response_model=PaginatedResponse[TradeShipmentResponse])
def get_import_shipments(
    customs_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("trade:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TradeShipmentResponse]:
    rows, meta = list_trade_shipments(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        direction="import",
        customs_status=customs_status,
        search=search,
    )
    return PaginatedResponse(items=[TradeShipmentResponse.model_validate(r) for r in rows], meta=meta)


@router.get("/exports", response_model=PaginatedResponse[TradeShipmentResponse])
def get_export_shipments(
    customs_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("trade:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TradeShipmentResponse]:
    rows, meta = list_trade_shipments(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        direction="export",
        customs_status=customs_status,
        search=search,
    )
    return PaginatedResponse(items=[TradeShipmentResponse.model_validate(r) for r in rows], meta=meta)


@router.post("/exports", response_model=TradeShipmentResponse, status_code=status.HTTP_201_CREATED)
def post_export_shipment(
    payload: TradeShipmentCreate,
    current_user: User = Depends(require_permissions("trade:write")),
    db: Session = Depends(get_db),
) -> TradeShipmentResponse:
    export_payload = payload.model_copy(update={"direction": "export"})
    return create_trade_shipment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=export_payload,
    )


@router.get("/international-suppliers", response_model=list[InternationalSupplierSummary])
def get_intl_suppliers(
    home_country: str = Query(default="United States"),
    current_user: User = Depends(require_permissions("trade:read")),
    db: Session = Depends(get_db),
) -> list[InternationalSupplierSummary]:
    return list_international_suppliers(
        db,
        organization_id=current_user.organization_id,
        home_country=home_country,
    )


@router.get("/analytics", response_model=TradeAnalyticsResponse)
def get_analytics(
    current_user: User = Depends(require_permissions("trade:read")),
    db: Session = Depends(get_db),
) -> TradeAnalyticsResponse:
    return get_trade_analytics(db, organization_id=current_user.organization_id)
