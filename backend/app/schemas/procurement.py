"""Pydantic schemas for Procurement Management."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BudgetCreate(BaseModel):
    fiscal_year: int = Field(ge=2020, le=2100)
    department: str = Field(min_length=2, max_length=80)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    allocated_amount: Decimal = Field(gt=0)


class BudgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    fiscal_year: int
    department: str
    currency: str
    allocated_amount: Decimal
    committed_amount: Decimal
    spent_amount: Decimal


class RequisitionCreate(BaseModel):
    requisition_number: str = Field(min_length=2, max_length=50)
    department: str = Field(min_length=2, max_length=80)
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    needed_by_date: Optional[date] = None
    estimated_total: Decimal = Field(ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None


class RequisitionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    requisition_number: str
    department: str
    requester_user_id: str
    priority: str
    needed_by_date: Optional[date]
    estimated_total: Decimal
    currency: str
    status: str
    approved_by_user_id: Optional[str]
    approved_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class QuotationCreate(BaseModel):
    supplier_id: str
    quoted_total: Decimal = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    lead_time_days: int = Field(default=7, ge=0)
    validity_date: Optional[date] = None
    notes: Optional[str] = None


class QuotationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rfq_id: str
    supplier_id: str
    quoted_total: Decimal
    currency: str
    lead_time_days: int
    validity_date: Optional[date]
    status: str
    notes: Optional[str]
    created_at: datetime


class RfqCreate(BaseModel):
    rfq_number: str = Field(min_length=2, max_length=50)
    title: str = Field(min_length=2, max_length=180)
    requisition_id: Optional[str] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None


class RfqResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rfq_number: str
    title: str
    requisition_id: Optional[str]
    due_date: Optional[date]
    status: str
    notes: Optional[str]
    quotations: list[QuotationResponse] = []
    created_at: datetime


class PurchaseOrderItemCreate(BaseModel):
    product_id: Optional[str] = None
    sku_snapshot: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=200)
    quantity_ordered: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0)


class PurchaseOrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    purchase_order_id: str
    product_id: Optional[str]
    sku_snapshot: str
    description: str
    quantity_ordered: int
    quantity_received: int
    unit_price: Decimal
    line_total: Decimal


class PurchaseOrderCreate(BaseModel):
    po_number: str = Field(min_length=2, max_length=50)
    supplier_id: str
    requisition_id: Optional[str] = None
    quotation_id: Optional[str] = None
    order_date: date
    expected_delivery_date: Optional[date] = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    tax_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: Optional[str] = None
    items: list[PurchaseOrderItemCreate] = Field(min_length=1)


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    po_number: str
    supplier_id: str
    requisition_id: Optional[str]
    quotation_id: Optional[str]
    order_date: date
    expected_delivery_date: Optional[date]
    currency: str
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    status: str
    created_by_user_id: str
    approved_by_user_id: Optional[str]
    approved_at: Optional[datetime]
    notes: Optional[str]
    items: list[PurchaseOrderItemResponse] = []
    created_at: datetime


class GoodsReceiptItemInput(BaseModel):
    po_item_id: str
    quantity_received: int = Field(ge=0)
    quantity_rejected: int = Field(default=0, ge=0)


class GoodsReceiptCreate(BaseModel):
    grn_number: str = Field(min_length=2, max_length=50)
    notes: Optional[str] = None
    items: list[GoodsReceiptItemInput] = Field(min_length=1)


class GoodsReceiptItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    po_item_id: str
    quantity_received: int
    quantity_rejected: int


class GoodsReceiptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    grn_number: str
    purchase_order_id: str
    received_by_user_id: str
    received_at: datetime
    notes: Optional[str]
    items: list[GoodsReceiptItemResponse] = []


class PurchaseInvoiceCreate(BaseModel):
    invoice_number: str = Field(min_length=2, max_length=64)
    purchase_order_id: str
    invoice_date: date
    due_date: date
    amount: Decimal = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None


class PurchaseInvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    invoice_number: str
    purchase_order_id: str
    supplier_id: str
    invoice_date: date
    due_date: date
    amount: Decimal
    currency: str
    status: str
    notes: Optional[str]
    created_at: datetime


class ProcurementSummaryResponse(BaseModel):
    total_purchase_orders: int
    pending_approval_orders: int
    open_orders: int
    received_orders: int
    total_committed_spend: Decimal
    total_invoiced_amount: Decimal
    pending_requisitions: int
