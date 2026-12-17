"""Delivery Management REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.delivery import (
    DeliveryAssignRequest,
    DeliveryCreate,
    DeliveryExceptionCreate,
    DeliveryExceptionResolve,
    DeliveryExceptionResponse,
    DeliveryPerformanceSummary,
    DeliveryRescheduleRequest,
    DeliveryResponse,
    DeliveryStatusUpdate,
    ProofOfDeliveryCreate,
    ProofOfDeliveryResponse,
)
from app.services.delivery_service import (
    assign_delivery_driver,
    create_delivery,
    get_delivery,
    get_delivery_performance_summary,
    get_proof_of_delivery,
    list_deliveries,
    list_delivery_exceptions,
    notify_customer_delivery,
    record_proof_of_delivery,
    report_delivery_exception,
    reschedule_delivery,
    resolve_delivery_exception,
    update_delivery_status,
)

router = APIRouter(prefix="/deliveries")


@router.get("/performance", response_model=DeliveryPerformanceSummary)
def get_performance_summary(
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> DeliveryPerformanceSummary:
    return get_delivery_performance_summary(db, organization_id=current_user.organization_id)


@router.get("", response_model=PaginatedResponse[DeliveryResponse])
def get_deliveries(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DeliveryResponse]:
    rows, meta = list_deliveries(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        status_filter=status_filter,
        search=search,
    )
    return PaginatedResponse[DeliveryResponse](
        items=[DeliveryResponse.model_validate(d) for d in rows],
        meta=meta,
    )


@router.post("", response_model=DeliveryResponse, status_code=status.HTTP_201_CREATED)
def post_delivery(
    payload: DeliveryCreate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> DeliveryResponse:
    return create_delivery(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/{delivery_id}", response_model=DeliveryResponse)
def get_delivery_detail(
    delivery_id: str,
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> DeliveryResponse:
    return get_delivery(db, organization_id=current_user.organization_id, delivery_id=delivery_id)


@router.post("/{delivery_id}/assign", response_model=DeliveryResponse)
def post_assign_delivery(
    delivery_id: str,
    payload: DeliveryAssignRequest,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> DeliveryResponse:
    return assign_delivery_driver(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        delivery_id=delivery_id,
        payload=payload,
    )


@router.patch("/{delivery_id}/status", response_model=DeliveryResponse)
def patch_delivery_status(
    delivery_id: str,
    payload: DeliveryStatusUpdate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> DeliveryResponse:
    return update_delivery_status(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        delivery_id=delivery_id,
        payload=payload,
    )


@router.post("/{delivery_id}/reschedule", response_model=DeliveryResponse)
def post_reschedule_delivery(
    delivery_id: str,
    payload: DeliveryRescheduleRequest,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> DeliveryResponse:
    return reschedule_delivery(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        delivery_id=delivery_id,
        payload=payload,
    )


@router.post("/{delivery_id}/notify", response_model=DeliveryResponse)
def post_notify_customer(
    delivery_id: str,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> DeliveryResponse:
    return notify_customer_delivery(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        delivery_id=delivery_id,
    )


@router.get("/{delivery_id}/pod", response_model=ProofOfDeliveryResponse)
def get_delivery_pod(
    delivery_id: str,
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> ProofOfDeliveryResponse:
    return get_proof_of_delivery(
        db, organization_id=current_user.organization_id, delivery_id=delivery_id
    )


@router.post("/{delivery_id}/pod", response_model=ProofOfDeliveryResponse, status_code=status.HTTP_201_CREATED)
def post_delivery_pod(
    delivery_id: str,
    payload: ProofOfDeliveryCreate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ProofOfDeliveryResponse:
    return record_proof_of_delivery(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        delivery_id=delivery_id,
        payload=payload,
    )


@router.get("/{delivery_id}/exceptions", response_model=list[DeliveryExceptionResponse])
def get_delivery_exceptions(
    delivery_id: str,
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> list[DeliveryExceptionResponse]:
    return [
        DeliveryExceptionResponse.model_validate(e)
        for e in list_delivery_exceptions(
            db, organization_id=current_user.organization_id, delivery_id=delivery_id
        )
    ]


@router.post("/{delivery_id}/exceptions", response_model=DeliveryExceptionResponse, status_code=status.HTTP_201_CREATED)
def post_delivery_exception(
    delivery_id: str,
    payload: DeliveryExceptionCreate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> DeliveryExceptionResponse:
    return report_delivery_exception(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        delivery_id=delivery_id,
        payload=payload,
    )


@router.patch("/exceptions/{exception_id}/resolve", response_model=DeliveryExceptionResponse)
def patch_resolve_delivery_exception(
    exception_id: str,
    payload: DeliveryExceptionResolve,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> DeliveryExceptionResponse:
    return resolve_delivery_exception(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        exception_id=exception_id,
        resolution_notes=payload.resolution_notes,
    )
