"""Pydantic schemas for Supplier Management."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SupplierCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=180)
    category: str = Field(default="General", max_length=80)
    tier: str = Field(default="tier_1", pattern="^(tier_1|tier_2|tier_3|strategic)$")
    country: str = Field(default="United States", max_length=80)
    city: Optional[str] = Field(default=None, max_length=80)
    tax_id: Optional[str] = Field(default=None, max_length=64)
    payment_terms: str = Field(default="NET_30", max_length=40)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    risk_level: str = Field(default="low", pattern="^(low|medium|high|critical)$")
    compliance_status: str = Field(default="compliant", pattern="^(compliant|pending_review|non_compliant)$")
    notes: Optional[str] = None


class SupplierUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    category: Optional[str] = Field(default=None, max_length=80)
    tier: Optional[str] = Field(default=None, pattern="^(tier_1|tier_2|tier_3|strategic)$")
    country: Optional[str] = Field(default=None, max_length=80)
    city: Optional[str] = Field(default=None, max_length=80)
    payment_terms: Optional[str] = Field(default=None, max_length=40)
    risk_level: Optional[str] = Field(default=None, pattern="^(low|medium|high|critical)$")
    compliance_status: Optional[str] = Field(default=None, pattern="^(compliant|pending_review|non_compliant)$")
    onboarding_status: Optional[str] = Field(default=None, pattern="^(pending|in_review|approved|suspended)$")
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    code: str
    name: str
    category: str
    tier: str
    country: str
    city: Optional[str]
    tax_id: Optional[str]
    payment_terms: str
    currency: str
    onboarding_status: str
    verification_status: str
    risk_level: str
    compliance_status: str
    overall_rating: Decimal
    is_active: bool
    verified_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime


class SupplierContactCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    role_title: Optional[str] = Field(default=None, max_length=80)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=40)
    is_primary: bool = False


class SupplierContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    supplier_id: str
    full_name: str
    role_title: Optional[str]
    email: EmailStr
    phone: Optional[str]
    is_primary: bool
    created_at: datetime


class SupplierContractCreate(BaseModel):
    contract_number: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=180)
    start_date: date
    end_date: date
    contract_value: Decimal = Field(ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    sla_on_time_target_pct: Decimal = Field(default=Decimal("95.00"), ge=0, le=100)
    terms_summary: Optional[str] = None


class SupplierContractResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    supplier_id: str
    contract_number: str
    title: str
    start_date: date
    end_date: date
    contract_value: Decimal
    currency: str
    sla_on_time_target_pct: Decimal
    status: str
    terms_summary: Optional[str]
    created_at: datetime


class SupplierPerformanceCreate(BaseModel):
    evaluation_period: str = Field(min_length=2, max_length=32)
    on_time_delivery_pct: Decimal = Field(ge=0, le=100)
    defect_rate_pct: Decimal = Field(ge=0, le=100)
    fulfillment_rate_pct: Decimal = Field(ge=0, le=100)
    avg_delay_days: Decimal = Field(default=Decimal("0"), ge=0)
    responsiveness_score: Decimal = Field(ge=0, le=100)
    cost_competitiveness_score: Decimal = Field(ge=0, le=100)
    notes: Optional[str] = None


class SupplierPerformanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    supplier_id: str
    evaluation_period: str
    on_time_delivery_pct: Decimal
    defect_rate_pct: Decimal
    fulfillment_rate_pct: Decimal
    avg_delay_days: Decimal
    responsiveness_score: Decimal
    cost_competitiveness_score: Decimal
    composite_score: Decimal
    notes: Optional[str]
    created_at: datetime


class SupplierDetailResponse(SupplierResponse):
    contacts: list[SupplierContactResponse] = []
    contracts: list[SupplierContractResponse] = []
    performance_records: list[SupplierPerformanceResponse] = []


class SupplierComparisonItem(BaseModel):
    supplier_id: str
    code: str
    name: str
    tier: str
    risk_level: str
    overall_rating: Decimal
    active_contracts: int
    latest_on_time_pct: Optional[Decimal]
    latest_defect_rate_pct: Optional[Decimal]
