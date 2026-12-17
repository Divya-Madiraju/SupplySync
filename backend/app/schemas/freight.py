"""Pydantic schemas for Freight Rates, Cost Estimation, and Transportation Expenses."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class FreightRateCreate(BaseModel):
    transporter_id: Optional[str] = None
    rate_name: str = Field(min_length=2, max_length=140)
    origin_region: str = Field(min_length=2, max_length=80)
    destination_region: str = Field(min_length=2, max_length=80)
    transport_mode: str = Field(default="road", pattern="^(road|ocean|air|rail|intermodal)$")
    base_fee: Decimal = Field(default=Decimal("0.00"), ge=0)
    rate_per_km: Decimal = Field(gt=0)
    rate_per_kg: Decimal = Field(default=Decimal("0.00"), ge=0)
    fuel_surcharge_pct: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None


class FreightRateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    transporter_id: Optional[str]
    rate_name: str
    origin_region: str
    destination_region: str
    transport_mode: str
    base_fee: Decimal
    rate_per_km: Decimal
    rate_per_kg: Decimal
    fuel_surcharge_pct: Decimal
    currency: str
    effective_from: Optional[date]
    effective_to: Optional[date]
    is_active: bool
    created_at: datetime


class FreightCostEstimateRequest(BaseModel):
    freight_rate_id: Optional[str] = None
    distance_km: Decimal = Field(gt=0)
    weight_kg: Decimal = Field(default=Decimal("0.00"), ge=0)
    toll_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    additional_charges: Decimal = Field(default=Decimal("0.00"), ge=0)
    fallback_rate_per_km: Decimal = Field(default=Decimal("1.85"), ge=0)


class FreightCostEstimateResponse(BaseModel):
    base_fee: Decimal
    distance_charge: Decimal
    weight_charge: Decimal
    fuel_surcharge: Decimal
    toll_and_extras: Decimal
    estimated_total_cost: Decimal
    cost_per_km: Decimal
    currency: str
    rate_applied: str


class TransportationExpenseCreate(BaseModel):
    shipment_id: Optional[str] = None
    vehicle_id: Optional[str] = None
    expense_type: str = Field(pattern="^(fuel|toll|customs|handling|detention|insurance|other)$")
    expense_date: date
    amount: Decimal = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    distance_km: Optional[Decimal] = Field(default=None, ge=0)
    notes: Optional[str] = None


class TransportationExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    shipment_id: Optional[str]
    vehicle_id: Optional[str]
    expense_type: str
    expense_date: date
    amount: Decimal
    currency: str
    distance_km: Optional[Decimal]
    notes: Optional[str]
    created_at: datetime


class FreightInvoiceCreate(BaseModel):
    invoice_number: str = Field(min_length=2, max_length=64)
    transporter_id: Optional[str] = None
    shipment_id: Optional[str] = None
    invoice_date: date
    due_date: date
    estimated_amount: Decimal = Field(ge=0)
    billed_amount: Decimal = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None


class FreightInvoicePaymentRequest(BaseModel):
    payment_reference: str = Field(min_length=2, max_length=80)


class FreightInvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    invoice_number: str
    transporter_id: Optional[str]
    shipment_id: Optional[str]
    invoice_date: date
    due_date: date
    estimated_amount: Decimal
    billed_amount: Decimal
    variance_amount: Decimal
    currency: str
    audit_status: str
    payment_reference: Optional[str]
    paid_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class FreightAuditReport(BaseModel):
    total_invoices: int
    approved_count: int
    disputed_count: int
    paid_count: int
    total_estimated_amount: Decimal
    total_billed_amount: Decimal
    total_variance_amount: Decimal
    total_expenses_amount: Decimal
