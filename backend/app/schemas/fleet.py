"""Pydantic schemas for Fleet Vehicles, Vehicle Types, Maintenance, and Fuel Records."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class VehicleTypeCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    max_payload_kg: Decimal = Field(gt=0)
    max_volume_cbm: Decimal = Field(gt=0)
    fuel_type: str = Field(default="diesel", pattern="^(diesel|gasoline|electric|hybrid|cng)$")
    refrigerated: bool = False


class VehicleTypeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    max_payload_kg: Decimal
    max_volume_cbm: Decimal
    fuel_type: str
    refrigerated: bool


class VehicleCreate(BaseModel):
    vehicle_type_id: Optional[str] = None
    transporter_id: Optional[str] = None
    home_warehouse_id: Optional[str] = None
    registration_number: str = Field(min_length=2, max_length=40)
    vin: Optional[str] = Field(default=None, max_length=64)
    make: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    year: int = Field(default=2025, ge=1990, le=2050)
    capacity_weight_kg: Decimal = Field(gt=0)
    capacity_volume_cbm: Decimal = Field(gt=0)
    odometer_km: int = Field(default=0, ge=0)
    notes: Optional[str] = None


class VehicleUpdate(BaseModel):
    status: Optional[str] = Field(
        default=None, pattern="^(available|assigned|maintenance|out_of_service)$"
    )
    odometer_km: Optional[int] = Field(default=None, ge=0)
    home_warehouse_id: Optional[str] = None
    notes: Optional[str] = None


class VehicleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    vehicle_type_id: Optional[str]
    transporter_id: Optional[str]
    home_warehouse_id: Optional[str]
    registration_number: str
    vin: Optional[str]
    make: str
    model: str
    year: int
    capacity_weight_kg: Decimal
    capacity_volume_cbm: Decimal
    odometer_km: int
    status: str
    is_active: bool
    notes: Optional[str]
    created_at: datetime


class MaintenanceCreate(BaseModel):
    maintenance_type: str = Field(default="preventive", pattern="^(preventive|corrective|inspection|tire_service)$")
    service_date: date
    next_service_date: Optional[date] = None
    odometer_km: int = Field(default=0, ge=0)
    cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    vendor_name: Optional[str] = None
    status: str = Field(default="scheduled", pattern="^(scheduled|in_progress|completed)$")
    notes: Optional[str] = None


class MaintenanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    vehicle_id: str
    maintenance_type: str
    service_date: date
    next_service_date: Optional[date]
    odometer_km: int
    cost: Decimal
    currency: str
    vendor_name: Optional[str]
    status: str
    notes: Optional[str]
    created_at: datetime


class FuelRecordCreate(BaseModel):
    fuel_date: date
    liters: Decimal = Field(gt=0)
    total_cost: Decimal = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    odometer_km: int = Field(ge=0)
    station_name: Optional[str] = None


class FuelRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    vehicle_id: str
    fuel_date: date
    liters: Decimal
    total_cost: Decimal
    currency: str
    odometer_km: int
    station_name: Optional[str]
    efficiency_km_per_liter: Optional[Decimal]
    created_at: datetime


class VehicleOperatingCostSummary(BaseModel):
    vehicle_id: str
    registration_number: str
    total_maintenance_cost: Decimal
    total_fuel_cost: Decimal
    total_operating_cost: Decimal
    total_fuel_liters: Decimal
    maintenance_count: int
    fuel_fill_count: int


class DriverCreate(BaseModel):
    transporter_id: Optional[str] = None
    employee_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=140)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[EmailStr] = None
    license_number: str = Field(min_length=3, max_length=64)
    license_class: str = Field(default="CDL-A", max_length=24)
    license_expiry_date: date
    notes: Optional[str] = None


class DriverUpdate(BaseModel):
    availability_status: Optional[str] = Field(
        default=None, pattern="^(available|on_duty|off_duty|on_leave)$"
    )
    safety_score: Optional[Decimal] = Field(default=None, ge=0, le=100)
    on_time_rate: Optional[Decimal] = Field(default=None, ge=0, le=100)
    license_expiry_date: Optional[date] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class DriverDocumentCreate(BaseModel):
    document_type: str = Field(pattern="^(cdl|medical_card|hazmat_endorsement|background_check)$")
    document_number: str = Field(min_length=2, max_length=64)
    issued_date: Optional[date] = None
    expiry_date: Optional[date] = None


class DriverDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    driver_id: str
    document_type: str
    document_number: str
    issued_date: Optional[date]
    expiry_date: Optional[date]
    verification_status: str


class DriverResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    transporter_id: Optional[str]
    employee_code: str
    full_name: str
    phone: Optional[str]
    email: Optional[str]
    license_number: str
    license_class: str
    license_expiry_date: date
    availability_status: str
    safety_score: Decimal
    on_time_rate: Decimal
    is_active: bool
    pii_redacted: bool = False
    documents: list[DriverDocumentResponse] = []
    created_at: datetime


class DriverComplianceAlert(BaseModel):
    driver_id: str
    employee_code: str
    full_name: str
    alert_type: str
    expiry_date: date
    days_remaining: int


class FleetAssignmentCreate(BaseModel):
    vehicle_id: str
    driver_id: str
    shipment_id: Optional[str] = None
    expected_return_at: Optional[datetime] = None
    notes: Optional[str] = None


class FleetAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    vehicle_id: str
    driver_id: str
    shipment_id: Optional[str]
    assigned_at: datetime
    expected_return_at: Optional[datetime]
    released_at: Optional[datetime]
    status: str
    notes: Optional[str]


class FleetUtilizationSummary(BaseModel):
    total_vehicles: int
    available_vehicles: int
    assigned_vehicles: int
    maintenance_vehicles: int
    utilization_pct: float
    total_drivers: int
    available_drivers: int
    on_duty_drivers: int
    active_assignments: int
