"""Pydantic schemas for Transporters and Transport Contracts."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class TransporterCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    service_modes: str = Field(default="road", max_length=120)
    country: str = Field(default="United States", max_length=80)
    city: Optional[str] = Field(default=None, max_length=80)
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(default=None, max_length=40)
    base_rate_per_km: Decimal = Field(default=Decimal("1.75"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None


class TransporterUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    service_modes: Optional[str] = Field(default=None, max_length=120)
    base_rate_per_km: Optional[Decimal] = Field(default=None, ge=0)
    on_time_pct: Optional[Decimal] = Field(default=None, ge=0, le=100)
    rating: Optional[Decimal] = Field(default=None, ge=0, le=5)
    status: Optional[str] = Field(default=None, pattern="^(active|suspended|inactive)$")
    notes: Optional[str] = None


class TransportContractCreate(BaseModel):
    contract_number: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=180)
    start_date: date
    end_date: date
    committed_capacity_shipments: int = Field(default=100, gt=0)
    rate_per_km: Decimal = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    sla_on_time_target_pct: Decimal = Field(default=Decimal("95.00"), ge=0, le=100)
    terms_summary: Optional[str] = None


class TransportContractResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    transporter_id: str
    contract_number: str
    title: str
    start_date: date
    end_date: date
    committed_capacity_shipments: int
    rate_per_km: Decimal
    currency: str
    sla_on_time_target_pct: Decimal
    status: str
    terms_summary: Optional[str]
    created_at: datetime


class TransporterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    code: str
    name: str
    service_modes: str
    country: str
    city: Optional[str]
    contact_email: Optional[str]
    contact_phone: Optional[str]
    base_rate_per_km: Decimal
    currency: str
    on_time_pct: Decimal
    rating: Decimal
    status: str
    is_active: bool
    notes: Optional[str]
    contracts: list[TransportContractResponse] = []
    created_at: datetime


class TransporterPerformanceReport(BaseModel):
    transporter_id: str
    code: str
    name: str
    active_contracts: int
    matched_shipments: int
    delivered_shipments: int
    delayed_shipments: int
    calculated_on_time_pct: Decimal
    base_rate_per_km: Decimal
    currency: str
