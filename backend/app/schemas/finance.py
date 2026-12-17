"""Pydantic schemas for Supply Chain Financial Management."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class VendorPaymentCreate(BaseModel):
    supplier_id: Optional[str] = None
    purchase_invoice_id: Optional[str] = None
    freight_invoice_id: Optional[str] = None
    amount: Decimal = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    payment_method: str = Field(default="ach", pattern="^(ach|wire|check|virtual_card)$")
    scheduled_date: date
    notes: Optional[str] = None


class VendorPaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    payment_number: str
    supplier_id: Optional[str]
    purchase_invoice_id: Optional[str]
    freight_invoice_id: Optional[str]
    approved_by_user_id: Optional[str]
    amount: Decimal
    currency: str
    payment_method: str
    scheduled_date: date
    paid_at: Optional[datetime]
    status: str
    reference_code: Optional[str]
    notes: Optional[str]
    created_at: datetime


class PaymentScheduleCreate(BaseModel):
    schedule_name: str = Field(min_length=2, max_length=120)
    supplier_id: Optional[str] = None
    purchase_invoice_id: Optional[str] = None
    freight_invoice_id: Optional[str] = None
    total_amount: Decimal = Field(gt=0)
    installment_count: int = Field(default=1, ge=1, le=60)
    frequency: str = Field(default="monthly", pattern="^(weekly|biweekly|monthly|milestone)$")
    next_due_date: date
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None


class PaymentScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    schedule_name: str
    supplier_id: Optional[str]
    purchase_invoice_id: Optional[str]
    freight_invoice_id: Optional[str]
    total_amount: Decimal
    installment_count: int
    frequency: str
    next_due_date: date
    currency: str
    status: str
    notes: Optional[str]
    created_at: datetime


class PayablesSummaryResponse(BaseModel):
    outstanding_purchase_invoices: int
    outstanding_purchase_amount: Decimal
    outstanding_freight_invoices: int
    outstanding_freight_amount: Decimal
    pending_payments_count: int
    pending_payments_amount: Decimal
    paid_payments_total: Decimal
    total_outstanding_payables: Decimal


class PaymentExecuteRequest(BaseModel):
    reference_code: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = None


class ReconcileRequest(BaseModel):
    notes: Optional[str] = None


class InvoiceReconciliationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    reconciliation_type: str
    purchase_invoice_id: Optional[str]
    purchase_order_id: Optional[str]
    goods_receipt_id: Optional[str]
    freight_invoice_id: Optional[str]
    expected_amount: Decimal
    invoiced_amount: Decimal
    variance_amount: Decimal
    match_status: str
    reconciled_by_user_id: Optional[str]
    reconciled_at: datetime
    notes: Optional[str]


class CostVarianceSummaryResponse(BaseModel):
    total_reconciliations: int
    matched_count: int
    variance_count: int
    total_expected_amount: Decimal
    total_invoiced_amount: Decimal
    net_variance_amount: Decimal
