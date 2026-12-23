"""Customer Order Management & Inventory Allocation REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.order import (
    CustomerOrderCancelRequest,
    CustomerOrderCreate,
    CustomerOrderCreateShipmentRequest,
    CustomerOrderFulfillRequest,
    CustomerOrderResponse,
    OrderAnalyticsResponse,
)
from app.services.order_service import (
    allocate_customer_order,
    cancel_customer_order,
    confirm_customer_order,
    create_customer_order,
    create_shipment_for_order,
    fulfill_customer_order,
    get_customer_order,
    get_order_analytics,
    list_customer_orders,
)

router = APIRouter(prefix="/orders")


@router.get("/analytics", response_model=OrderAnalyticsResponse)
def order_analytics(
    current_user: User = Depends(require_permissions("orders:read")),
    db: Session = Depends(get_db),
) -> OrderAnalyticsResponse:
    return get_order_analytics(db, organization_id=current_user.organization_id)


@router.get("", response_model=list[CustomerOrderResponse])
def get_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("orders:read")),
    db: Session = Depends(get_db),
) -> list[CustomerOrderResponse]:
    return list_customer_orders(
        db,
        organization_id=current_user.organization_id,
        status_filter=status_filter,
        search=search,
    )


@router.post("", response_model=CustomerOrderResponse, status_code=status.HTTP_201_CREATED)
def post_order(
    payload: CustomerOrderCreate,
    current_user: User = Depends(require_permissions("orders:write")),
    db: Session = Depends(get_db),
) -> CustomerOrderResponse:
    return create_customer_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/{order_id}", response_model=CustomerOrderResponse)
def get_order_detail(
    order_id: str,
    current_user: User = Depends(require_permissions("orders:read")),
    db: Session = Depends(get_db),
) -> CustomerOrderResponse:
    return get_customer_order(
        db, organization_id=current_user.organization_id, order_id=order_id
    )


@router.post("/{order_id}/confirm", response_model=CustomerOrderResponse)
def confirm_order(
    order_id: str,
    current_user: User = Depends(require_permissions("orders:write")),
    db: Session = Depends(get_db),
) -> CustomerOrderResponse:
    return confirm_customer_order(
        db, organization_id=current_user.organization_id, actor=current_user, order_id=order_id
    )


@router.post("/{order_id}/allocate", response_model=CustomerOrderResponse)
def allocate_order(
    order_id: str,
    current_user: User = Depends(require_permissions("orders:write")),
    db: Session = Depends(get_db),
) -> CustomerOrderResponse:
    return allocate_customer_order(
        db, organization_id=current_user.organization_id, actor=current_user, order_id=order_id
    )


@router.post("/{order_id}/fulfill", response_model=CustomerOrderResponse)
def fulfill_order(
    order_id: str,
    payload: CustomerOrderFulfillRequest | None = None,
    current_user: User = Depends(require_permissions("orders:fulfill")),
    db: Session = Depends(get_db),
) -> CustomerOrderResponse:
    return fulfill_customer_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        order_id=order_id,
        payload=payload or CustomerOrderFulfillRequest(),
    )


@router.post("/{order_id}/cancel", response_model=CustomerOrderResponse)
def cancel_order(
    order_id: str,
    payload: CustomerOrderCancelRequest | None = None,
    current_user: User = Depends(require_permissions("orders:write")),
    db: Session = Depends(get_db),
) -> CustomerOrderResponse:
    return cancel_customer_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        order_id=order_id,
        payload=payload,
    )


@router.post("/{order_id}/create-shipment", status_code=status.HTTP_201_CREATED)
def dispatch_order_shipment(
    order_id: str,
    payload: CustomerOrderCreateShipmentRequest | None = None,
    current_user: User = Depends(require_permissions("orders:fulfill")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return create_shipment_for_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        order_id=order_id,
        payload=payload,
    )
