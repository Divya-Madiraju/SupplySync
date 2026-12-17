"""Freight Cost & Rate Management REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.freight import (
    FreightAuditReport,
    FreightCostEstimateRequest,
    FreightCostEstimateResponse,
    FreightInvoiceCreate,
    FreightInvoicePaymentRequest,
    FreightInvoiceResponse,
    FreightRateCreate,
    FreightRateResponse,
    TransportationExpenseCreate,
    TransportationExpenseResponse,
)
from app.services.freight_service import (
    create_freight_invoice,
    create_freight_rate,
    estimate_freight_cost,
    get_freight_audit_report,
    list_freight_invoices,
    list_freight_rates,
    list_transportation_expenses,
    pay_freight_invoice,
    record_transportation_expense,
)

router = APIRouter(prefix="/freight")


@router.get("/rates", response_model=list[FreightRateResponse])
def get_rates(
    current_user: User = Depends(require_permissions("freight:read")),
    db: Session = Depends(get_db),
) -> list[FreightRateResponse]:
    return [
        FreightRateResponse.model_validate(r)
        for r in list_freight_rates(db, organization_id=current_user.organization_id)
    ]


@router.post("/rates", response_model=FreightRateResponse, status_code=status.HTTP_201_CREATED)
def post_rate(
    payload: FreightRateCreate,
    current_user: User = Depends(require_permissions("freight:write")),
    db: Session = Depends(get_db),
) -> FreightRateResponse:
    return create_freight_rate(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/estimate", response_model=FreightCostEstimateResponse)
def post_estimate_freight(
    payload: FreightCostEstimateRequest,
    current_user: User = Depends(require_permissions("freight:read")),
    db: Session = Depends(get_db),
) -> FreightCostEstimateResponse:
    return estimate_freight_cost(
        db, organization_id=current_user.organization_id, payload=payload
    )


@router.get("/expenses", response_model=list[TransportationExpenseResponse])
def get_expenses(
    current_user: User = Depends(require_permissions("freight:read")),
    db: Session = Depends(get_db),
) -> list[TransportationExpenseResponse]:
    return [
        TransportationExpenseResponse.model_validate(e)
        for e in list_transportation_expenses(db, organization_id=current_user.organization_id)
    ]


@router.post("/expenses", response_model=TransportationExpenseResponse, status_code=status.HTTP_201_CREATED)
def post_expense(
    payload: TransportationExpenseCreate,
    current_user: User = Depends(require_permissions("freight:write")),
    db: Session = Depends(get_db),
) -> TransportationExpenseResponse:
    return record_transportation_expense(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/invoices", response_model=list[FreightInvoiceResponse])
def get_freight_invoices(
    current_user: User = Depends(require_permissions("freight:read")),
    db: Session = Depends(get_db),
) -> list[FreightInvoiceResponse]:
    return [
        FreightInvoiceResponse.model_validate(i)
        for i in list_freight_invoices(db, organization_id=current_user.organization_id)
    ]


@router.post("/invoices", response_model=FreightInvoiceResponse, status_code=status.HTTP_201_CREATED)
def post_freight_invoice(
    payload: FreightInvoiceCreate,
    current_user: User = Depends(require_permissions("freight:write")),
    db: Session = Depends(get_db),
) -> FreightInvoiceResponse:
    return create_freight_invoice(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/invoices/{invoice_id}/pay", response_model=FreightInvoiceResponse)
def post_pay_freight_invoice(
    invoice_id: str,
    payload: FreightInvoicePaymentRequest,
    current_user: User = Depends(require_permissions("freight:write")),
    db: Session = Depends(get_db),
) -> FreightInvoiceResponse:
    return pay_freight_invoice(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        invoice_id=invoice_id,
        payment_reference=payload.payment_reference,
    )


@router.get("/audit-report", response_model=FreightAuditReport)
def get_audit_report(
    current_user: User = Depends(require_permissions("freight:read")),
    db: Session = Depends(get_db),
) -> FreightAuditReport:
    return get_freight_audit_report(db, organization_id=current_user.organization_id)
