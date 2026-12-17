"""Inventory Control REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams, paginate_select
from app.core.security import require_permissions
from app.models.auth import User
from app.models.warehouse_inventory import InventoryTransfer, StockMovement
from app.schemas.warehouse_inventory import (
    InventoryCreateOrAdjust,
    InventoryItemResponse,
    InventoryTransferCreate,
    InventoryTransferResponse,
    InventoryValuationSummary,
    StockMovementResponse,
)
from app.services.warehouse_inventory_service import (
    adjust_inventory,
    complete_transfer,
    create_and_dispatch_transfer,
    get_inventory_valuation_summary,
    list_inventory,
)

router = APIRouter(prefix="/inventory")


@router.get("/valuation", response_model=InventoryValuationSummary)
def get_valuation(
    current_user: User = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> InventoryValuationSummary:
    return get_inventory_valuation_summary(db, organization_id=current_user.organization_id)


@router.get("", response_model=PaginatedResponse[InventoryItemResponse])
def get_inventory(
    warehouse_id: str | None = Query(default=None),
    low_stock_only: bool = Query(default=False),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[InventoryItemResponse]:
    rows, meta = list_inventory(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        warehouse_id=warehouse_id,
        low_stock_only=low_stock_only,
    )
    return PaginatedResponse[InventoryItemResponse](items=rows, meta=meta)


@router.post("/adjustments", response_model=InventoryItemResponse, status_code=status.HTTP_200_OK)
def post_inventory_adjustment(
    payload: InventoryCreateOrAdjust,
    current_user: User = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> InventoryItemResponse:
    return adjust_inventory(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/movements", response_model=PaginatedResponse[StockMovementResponse])
def get_movements(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StockMovementResponse]:
    stmt = (
        select(StockMovement)
        .where(StockMovement.organization_id == current_user.organization_id)
        .order_by(StockMovement.created_at.desc())
    )
    rows, meta = paginate_select(db, stmt, pagination)
    return PaginatedResponse[StockMovementResponse](
        items=[StockMovementResponse.model_validate(m) for m in rows],
        meta=meta,
    )


@router.get("/transfers", response_model=list[InventoryTransferResponse])
def get_transfers(
    current_user: User = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[InventoryTransferResponse]:
    rows = (
        db.execute(
            select(InventoryTransfer)
            .where(InventoryTransfer.organization_id == current_user.organization_id)
            .order_by(InventoryTransfer.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [InventoryTransferResponse.model_validate(t) for t in rows]


@router.post("/transfers", response_model=InventoryTransferResponse, status_code=status.HTTP_201_CREATED)
def post_transfer(
    payload: InventoryTransferCreate,
    current_user: User = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> InventoryTransferResponse:
    return create_and_dispatch_transfer(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/transfers/{transfer_id}/complete", response_model=InventoryTransferResponse)
def post_complete_transfer(
    transfer_id: str,
    current_user: User = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> InventoryTransferResponse:
    return complete_transfer(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        transfer_id=transfer_id,
    )
