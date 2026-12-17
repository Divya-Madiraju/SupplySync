"""Supply Chain Finance REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.finance import (
    PayablesSummaryResponse,
    PaymentScheduleCreate,
    PaymentScheduleResponse,
    VendorPaymentCreate,
    VendorPaymentResponse,
)
from app.services.finance_service import (
    create_payment_schedule,
    create_vendor_payment,
    get_payables_summary,
    list_payment_schedules,
    list_vendor_payments,
)

router = APIRouter(prefix="/finance")


@router.get("/payables", response_model=PayablesSummaryResponse)
def get_payables(
    current_user: User = Depends(require_permissions("finance:read")),
    db: Session = Depends(get_db),
) -> PayablesSummaryResponse:
    return get_payables_summary(db, organization_id=current_user.organization_id)


@router.get("/payments", response_model=PaginatedResponse[VendorPaymentResponse])
def get_payments(
    status_filter: str | None = Query(default=None, alias="status"),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("finance:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[VendorPaymentResponse]:
    rows, meta = list_vendor_payments(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        status_filter=status_filter,
    )
    return PaginatedResponse(
        items=[VendorPaymentResponse.model_validate(r) for r in rows],
        meta=meta,
    )


@router.post("/payments", response_model=VendorPaymentResponse, status_code=status.HTTP_201_CREATED)
def post_payment(
    payload: VendorPaymentCreate,
    current_user: User = Depends(require_permissions("finance:write")),
    db: Session = Depends(get_db),
) -> VendorPaymentResponse:
    return create_vendor_payment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/schedules", response_model=list[PaymentScheduleResponse])
def get_schedules(
    current_user: User = Depends(require_permissions("finance:read")),
    db: Session = Depends(get_db),
) -> list[PaymentScheduleResponse]:
    return [
        PaymentScheduleResponse.model_validate(s)
        for s in list_payment_schedules(db, organization_id=current_user.organization_id)
    ]


@router.post("/schedules", response_model=PaymentScheduleResponse, status_code=status.HTTP_201_CREATED)
def post_schedule(
    payload: PaymentScheduleCreate,
    current_user: User = Depends(require_permissions("finance:write")),
    db: Session = Depends(get_db),
) -> PaymentScheduleResponse:
    return create_payment_schedule(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )
