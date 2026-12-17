"""Pydantic schemas for Import/Export Trade & Customs Management."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CustomsMilestoneCreate(BaseModel):
    milestone_code: str = Field(min_length=2, max_length=48)
    location: Optional[str] = Field(default=None, max_length=160)
    status: str = Field(default="completed", pattern="^(pending|completed|hold)$")
    customs_status_override: Optional[str] = Field(
        default=None, pattern="^(pending|submitted|inspection_hold|cleared|released)$"
    )
    notes: Optional[str] = None


class CustomsMilestoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    trade_shipment_id: str
    milestone_code: str
    location: Optional[str]
    status: str
    occurred_at: datetime
    notes: Optional[str]


class TradeShipmentCreate(BaseModel):
    trade_number: Optional[str] = Field(default=None, max_length=50)
    direction: str = Field(default="import", pattern="^(import|export)$")
    shipment_id: Optional[str] = None
    supplier_id: Optional[str] = None
    purchase_order_id: Optional[str] = None
    origin_country: str = Field(default="CN", min_length=2, max_length=2)
    destination_country: str = Field(default="US", min_length=2, max_length=2)
    port_of_loading: Optional[str] = Field(default=None, max_length=120)
    port_of_discharge: Optional[str] = Field(default=None, max_length=120)
    incoterm: str = Field(default="FOB", pattern="^(EXW|FCA|FAS|FOB|CFR|CIF|CPT|CIP|DAP|DPU|DDP)$")
    hs_code: Optional[str] = Field(default=None, max_length=32)
    declared_value: Decimal = Field(default=Decimal("0.00"), ge=0)
    duty_rate_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
    estimated_duty_amount: Optional[Decimal] = Field(default=None, ge=0)
    other_charges_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    broker_name: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = None


class TradeStatusUpdate(BaseModel):
    customs_status: str = Field(pattern="^(pending|submitted|inspection_hold|cleared|released)$")
    notes: Optional[str] = None


class TradeShipmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    trade_number: str
    direction: str
    shipment_id: Optional[str]
    supplier_id: Optional[str]
    purchase_order_id: Optional[str]
    origin_country: str
    destination_country: str
    port_of_loading: Optional[str]
    port_of_discharge: Optional[str]
    incoterm: str
    hs_code: Optional[str]
    declared_value: Decimal
    duty_rate_percent: Decimal
    estimated_duty_amount: Decimal
    other_charges_amount: Decimal
    currency: str
    customs_status: str
    broker_name: Optional[str]
    notes: Optional[str]
    milestones: list[CustomsMilestoneResponse] = []
    created_at: datetime


class InternationalSupplierSummary(BaseModel):
    supplier_id: str
    code: str
    name: str
    country: str
    currency: str
    trade_count: int
    total_declared_value: Decimal


class TradeAnalyticsResponse(BaseModel):
    total_shipments: int
    import_count: int
    export_count: int
    cleared_count: int
    inspection_hold_count: int
    pending_count: int
    total_declared_value: Decimal
    total_estimated_duty: Decimal
    total_other_charges: Decimal
    total_landed_charges: Decimal
    clearance_source_note: str
    corridors: dict[str, int]
