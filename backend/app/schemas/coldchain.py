"""Pydantic schemas for Cold Chain Management & Excursion Detection."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ColdChainProfileCreate(BaseModel):
    product_id: str
    warehouse_id: Optional[str] = None
    min_temp_c: Decimal = Field(ge=-80, le=50)
    max_temp_c: Decimal = Field(ge=-80, le=60)
    target_humidity_pct: Optional[Decimal] = Field(default=None, ge=0, le=100)
    monitoring_interval_minutes: int = Field(default=15, ge=1, le=1440)


class ColdChainProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    product_id: str
    warehouse_id: Optional[str]
    min_temp_c: Decimal
    max_temp_c: Decimal
    target_humidity_pct: Optional[Decimal]
    monitoring_interval_minutes: int
    is_active: bool
    created_at: datetime


class TemperatureReadingCreate(BaseModel):
    profile_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    shipment_id: Optional[str] = None
    sensor_id: str = Field(default="SIM-SENSOR-01", min_length=2, max_length=64)
    temperature_c: Decimal = Field(ge=-100, le=100)
    humidity_pct: Optional[Decimal] = Field(default=None, ge=0, le=100)
    is_simulated: bool = True
    notes: Optional[str] = None


class TemperatureReadingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    profile_id: Optional[str]
    warehouse_id: Optional[str]
    shipment_id: Optional[str]
    sensor_id: str
    temperature_c: Decimal
    humidity_pct: Optional[Decimal]
    is_simulated: bool
    is_excursion: bool
    recorded_at: datetime
    notes: Optional[str]


class TemperatureExcursionAlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reading_id: str
    profile_id: Optional[str]
    warehouse_id: Optional[str]
    shipment_id: Optional[str]
    severity: str
    deviation_c: Decimal
    status: str
    acknowledged_by_user_id: Optional[str]
    notes: Optional[str]
    created_at: datetime


class ColdChainComplianceReportResponse(BaseModel):
    total_profiles: int
    total_readings: int
    simulated_readings_count: int
    excursion_count: int
    open_alerts_count: int
    compliance_rate_percent: Decimal
    telemetry_disclosure: str
