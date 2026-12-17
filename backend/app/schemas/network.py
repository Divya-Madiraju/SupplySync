"""Pydantic schemas for Distribution Network Management."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class DistributionZoneCreate(BaseModel):
    zone_code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    region: str = Field(min_length=2, max_length=80)
    countries_csv: str = Field(default="US", min_length=2, max_length=255)
    target_sla_hours: int = Field(default=48, ge=1, le=720)


class DistributionZoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    zone_code: str
    name: str
    region: str
    countries_csv: str
    target_sla_hours: int
    is_active: bool
    created_at: datetime


class DistributionCenterCreate(BaseModel):
    warehouse_id: str
    zone_id: Optional[str] = None
    dc_tier: str = Field(
        default="regional_dc", pattern="^(primary_hub|regional_dc|last_mile_depot)$"
    )
    daily_throughput_capacity: int = Field(default=2000, ge=1)
    operating_cost_per_unit: Decimal = Field(default=Decimal("1.2500"), ge=0)


class DistributionCenterResponse(BaseModel):
    id: str
    organization_id: str
    warehouse_id: str
    warehouse_code: str
    warehouse_name: str
    region: str
    zone_id: Optional[str]
    dc_tier: str
    daily_throughput_capacity: int
    operating_cost_per_unit: Decimal
    total_capacity_units: int
    occupied_units: int
    utilization_percent: Decimal
    status: str


class NetworkTransferCreate(BaseModel):
    source_dc_id: str
    destination_dc_id: str
    product_id: Optional[str] = None
    route_id: Optional[str] = None
    quantity: int = Field(default=1, ge=1)
    estimated_cost: Optional[Decimal] = Field(default=None, ge=0)
    notes: Optional[str] = None


class NetworkTransferResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    plan_number: str
    source_dc_id: str
    destination_dc_id: str
    product_id: Optional[str]
    route_id: Optional[str]
    shipment_id: Optional[str]
    quantity: int
    estimated_cost: Decimal
    status: str
    notes: Optional[str]
    created_at: datetime


class NetworkAnalyticsResponse(BaseModel):
    total_zones: int
    total_centers: int
    active_centers: int
    avg_capacity_utilization_percent: Decimal
    total_transfers: int
    dispatched_transfers: int
    total_estimated_transfer_cost: Decimal
