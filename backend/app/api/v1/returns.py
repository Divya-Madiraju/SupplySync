"""Reverse Logistics & Returns REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.returns import (
    DisposalRecordCreate,
    DisposalRecordResponse,
    RepairOrderComplete,
    RepairOrderCreate,
    RepairOrderResponse,
    ReturnAuthorizationCreate,
    ReturnAuthorizationResponse,
    ReturnInspectionCreate,
    ReturnInspectionResponse,
    ReverseLogisticsAnalyticsResponse,
    RmaApproveRequest,
    RmaRejectRequest,
    RmaReplacementRequest,
)
from app.services.returns_service import (
    approve_rma,
    complete_disposal_record,
    complete_repair_order,
    create_disposal_record,
    create_repair_order,
    create_rma,
    get_reverse_logistics_analytics,
    get_rma,
    inspect_return,
    issue_rma_replacement,
    list_disposals,
    list_repair_orders,
    list_rma_inspections,
    list_rmas,
    receive_rma,
    reject_rma,
    start_repair_order,
)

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


@router.post("/rmas/{rma_id}/approve", response_model=ReturnAuthorizationResponse)
def post_approve_rma(
    rma_id: str,
    payload: RmaApproveRequest | None = None,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> ReturnAuthorizationResponse:
    return approve_rma(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        rma_id=rma_id,
        payload=payload,
    )


@router.post("/rmas/{rma_id}/reject", response_model=ReturnAuthorizationResponse)
def post_reject_rma(
    rma_id: str,
    payload: RmaRejectRequest,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> ReturnAuthorizationResponse:
    return reject_rma(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        rma_id=rma_id,
        reason=payload.reason,
    )


@router.post("/rmas/{rma_id}/receive", response_model=ReturnAuthorizationResponse)
def post_receive_rma(
    rma_id: str,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> ReturnAuthorizationResponse:
    return receive_rma(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        rma_id=rma_id,
    )


@router.post("/rmas/{rma_id}/replace", response_model=ReturnAuthorizationResponse)
def post_replace_rma(
    rma_id: str,
    payload: RmaReplacementRequest,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> ReturnAuthorizationResponse:
    return issue_rma_replacement(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        rma_id=rma_id,
        payload=payload,
    )


@router.get("/rmas/{rma_id}/inspections", response_model=list[ReturnInspectionResponse])
def get_rma_inspections(
    rma_id: str,
    current_user: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[ReturnInspectionResponse]:
    return [
        ReturnInspectionResponse.model_validate(i)
        for i in list_rma_inspections(
            db, organization_id=current_user.organization_id, rma_id=rma_id
        )
    ]


@router.post("/rmas/{rma_id}/inspect", response_model=ReturnInspectionResponse, status_code=status.HTTP_201_CREATED)
def post_inspect_rma(
    rma_id: str,
    payload: ReturnInspectionCreate,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> ReturnInspectionResponse:
    return inspect_return(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        rma_id=rma_id,
        payload=payload,
    )


@router.get("/repairs", response_model=list[RepairOrderResponse])
def get_repairs(
    rma_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[RepairOrderResponse]:
    return [
        RepairOrderResponse.model_validate(o)
        for o in list_repair_orders(
            db,
            organization_id=current_user.organization_id,
            rma_id=rma_id,
            status_filter=status_filter,
        )
    ]


@router.post("/repairs", response_model=RepairOrderResponse, status_code=status.HTTP_201_CREATED)
def post_repair(
    payload: RepairOrderCreate,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> RepairOrderResponse:
    return create_repair_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/repairs/{repair_id}/start", response_model=RepairOrderResponse)
def post_start_repair(
    repair_id: str,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> RepairOrderResponse:
    return start_repair_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        repair_id=repair_id,
    )


@router.post("/repairs/{repair_id}/complete", response_model=RepairOrderResponse)
def post_complete_repair(
    repair_id: str,
    payload: RepairOrderComplete,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> RepairOrderResponse:
    return complete_repair_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        repair_id=repair_id,
        payload=payload,
    )


@router.get("/disposals", response_model=list[DisposalRecordResponse])
def get_disposals(
    rma_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[DisposalRecordResponse]:
    return [
        DisposalRecordResponse.model_validate(d)
        for d in list_disposals(db, organization_id=current_user.organization_id, rma_id=rma_id)
    ]


@router.post("/disposals", response_model=DisposalRecordResponse, status_code=status.HTTP_201_CREATED)
def post_disposal(
    payload: DisposalRecordCreate,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> DisposalRecordResponse:
    return create_disposal_record(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/disposals/{disposal_id}/complete", response_model=DisposalRecordResponse)
def post_complete_disposal(
    disposal_id: str,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> DisposalRecordResponse:
    return complete_disposal_record(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        disposal_id=disposal_id,
    )


@router.get("/analytics", response_model=ReverseLogisticsAnalyticsResponse)
def get_analytics(
    current_user: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> ReverseLogisticsAnalyticsResponse:
    return get_reverse_logistics_analytics(db, organization_id=current_user.organization_id)
