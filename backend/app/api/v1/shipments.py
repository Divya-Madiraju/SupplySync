"""Shipment Management REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.shipment import (
    ShipmentCancelRequest,
    ShipmentCreate,
    ShipmentDocumentCreate,
    ShipmentDocumentResponse,
    ShipmentExceptionCreate,
    ShipmentExceptionResolve,
    ShipmentExceptionResponse,
    ShipmentFromSourceRequest,
    ShipmentMilestoneCreate,
    ShipmentMilestoneResponse,
    ShipmentMilestoneUpdate,
    ShipmentResponse,
    ShipmentTrackingSummaryResponse,
    ShipmentUpdate,
    SimulateGpsRequest,
    TrackingEventCreate,
    TrackingEventResponse,
)
from app.services.shipment_service import (
    add_shipment_document,
    add_shipment_milestone,
    cancel_shipment,
    create_shipment,
    create_shipment_from_goods_receipt,
    create_shipment_from_purchase_order,
    get_shipment,
    get_shipment_tracking_summary,
    list_delayed_shipments,
    list_shipment_exceptions,
    list_shipment_milestones,
    list_shipments,
    record_tracking_event,
    report_shipment_exception,
    resolve_shipment_exception,
    simulate_gps_checkpoint,
    update_shipment,
    update_shipment_milestone,
)

router = APIRouter(prefix="/shipments")


@router.get("/delayed", response_model=list[ShipmentResponse])
def get_delayed_shipments(
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> list[ShipmentResponse]:
    return [
        ShipmentResponse.model_validate(s)
        for s in list_delayed_shipments(db, organization_id=current_user.organization_id)
    ]


@router.get("", response_model=PaginatedResponse[ShipmentResponse])
def get_shipments(
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = Query(default=None),
    search: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ShipmentResponse]:
    rows, meta = list_shipments(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        status_filter=status_filter,
        priority=priority,
        search=search,
    )
    return PaginatedResponse[ShipmentResponse](
        items=[ShipmentResponse.model_validate(s) for s in rows],
        meta=meta,
    )


@router.post("", response_model=ShipmentResponse, status_code=status.HTTP_201_CREATED)
def post_shipment(
    payload: ShipmentCreate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentResponse:
    return create_shipment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/from-purchase-order/{po_id}", response_model=ShipmentResponse, status_code=status.HTTP_201_CREATED)
def post_shipment_from_po(
    po_id: str,
    payload: ShipmentFromSourceRequest,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentResponse:
    return create_shipment_from_purchase_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        po_id=po_id,
        payload=payload,
    )


@router.post("/from-goods-receipt/{grn_id}", response_model=ShipmentResponse, status_code=status.HTTP_201_CREATED)
def post_shipment_from_grn(
    grn_id: str,
    payload: ShipmentFromSourceRequest,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentResponse:
    return create_shipment_from_goods_receipt(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        grn_id=grn_id,
        payload=payload,
    )


@router.get("/{shipment_id}", response_model=ShipmentResponse)
def get_shipment_detail(
    shipment_id: str,
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> ShipmentResponse:
    return get_shipment(db, organization_id=current_user.organization_id, shipment_id=shipment_id)


@router.patch("/{shipment_id}", response_model=ShipmentResponse)
def patch_shipment(
    shipment_id: str,
    payload: ShipmentUpdate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentResponse:
    return update_shipment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        shipment_id=shipment_id,
        payload=payload,
    )


@router.post("/{shipment_id}/cancel", response_model=ShipmentResponse)
def post_cancel_shipment(
    shipment_id: str,
    payload: ShipmentCancelRequest,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentResponse:
    return cancel_shipment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        shipment_id=shipment_id,
        reason=payload.reason,
    )


@router.post("/{shipment_id}/documents", response_model=ShipmentDocumentResponse, status_code=status.HTTP_201_CREATED)
def post_shipment_document(
    shipment_id: str,
    payload: ShipmentDocumentCreate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentDocumentResponse:
    return add_shipment_document(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        shipment_id=shipment_id,
        payload=payload,
    )


@router.get("/{shipment_id}/tracking", response_model=ShipmentTrackingSummaryResponse)
def get_tracking_timeline(
    shipment_id: str,
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> ShipmentTrackingSummaryResponse:
    return get_shipment_tracking_summary(
        db,
        organization_id=current_user.organization_id,
        shipment_id=shipment_id,
    )


@router.post("/{shipment_id}/tracking-events", response_model=TrackingEventResponse, status_code=status.HTTP_201_CREATED)
def post_tracking_event(
    shipment_id: str,
    payload: TrackingEventCreate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> TrackingEventResponse:
    return record_tracking_event(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        shipment_id=shipment_id,
        payload=payload,
    )


@router.post("/{shipment_id}/simulate-gps", response_model=TrackingEventResponse, status_code=status.HTTP_201_CREATED)
def post_simulate_gps(
    shipment_id: str,
    payload: SimulateGpsRequest,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> TrackingEventResponse:
    return simulate_gps_checkpoint(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        shipment_id=shipment_id,
        payload=payload,
    )


@router.get("/{shipment_id}/milestones", response_model=list[ShipmentMilestoneResponse])
def get_milestones(
    shipment_id: str,
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> list[ShipmentMilestoneResponse]:
    return [
        ShipmentMilestoneResponse.model_validate(m)
        for m in list_shipment_milestones(
            db, organization_id=current_user.organization_id, shipment_id=shipment_id
        )
    ]


@router.post("/{shipment_id}/milestones", response_model=ShipmentMilestoneResponse, status_code=status.HTTP_201_CREATED)
def post_milestone(
    shipment_id: str,
    payload: ShipmentMilestoneCreate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentMilestoneResponse:
    return add_shipment_milestone(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        shipment_id=shipment_id,
        payload=payload,
    )


@router.patch("/milestones/{milestone_id}", response_model=ShipmentMilestoneResponse)
def patch_milestone(
    milestone_id: str,
    payload: ShipmentMilestoneUpdate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentMilestoneResponse:
    return update_shipment_milestone(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        milestone_id=milestone_id,
        payload=payload,
    )


@router.get("/{shipment_id}/exceptions", response_model=list[ShipmentExceptionResponse])
def get_exceptions(
    shipment_id: str,
    current_user: User = Depends(require_permissions("shipments:read")),
    db: Session = Depends(get_db),
) -> list[ShipmentExceptionResponse]:
    return [
        ShipmentExceptionResponse.model_validate(e)
        for e in list_shipment_exceptions(
            db, organization_id=current_user.organization_id, shipment_id=shipment_id
        )
    ]


@router.post("/{shipment_id}/exceptions", response_model=ShipmentExceptionResponse, status_code=status.HTTP_201_CREATED)
def post_exception(
    shipment_id: str,
    payload: ShipmentExceptionCreate,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentExceptionResponse:
    return report_shipment_exception(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        shipment_id=shipment_id,
        payload=payload,
    )


@router.patch("/exceptions/{exception_id}/resolve", response_model=ShipmentExceptionResponse)
def patch_resolve_exception(
    exception_id: str,
    payload: ShipmentExceptionResolve,
    current_user: User = Depends(require_permissions("shipments:write")),
    db: Session = Depends(get_db),
) -> ShipmentExceptionResponse:
    return resolve_shipment_exception(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        exception_id=exception_id,
        resolution_notes=payload.resolution_notes,
    )
