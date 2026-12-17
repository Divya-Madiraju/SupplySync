"""Pydantic schemas for Delivery Management and Driver Assignments."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class DeliveryCreate(BaseModel):
    delivery_number: Optional[str] = Field(default=None, max_length=50)
    shipment_id: Optional[str] = None
    route_id: Optional[str] = None
    recipient_name: str = Field(min_length=2, max_length=160)
    recipient_phone: Optional[str] = Field(default=None, max_length=40)
    recipient_email: Optional[EmailStr] = None
    delivery_address: str = Field(min_length=3, max_length=255)
    city: Optional[str] = Field(default=None, max_length=80)
    country: str = Field(default="United States", max_length=80)
    scheduled_date: date
    time_window_start: Optional[str] = Field(default=None, max_length=16)
    time_window_end: Optional[str] = Field(default=None, max_length=16)
    total_units: int = Field(default=1, gt=0)
    notes: Optional[str] = None


class DeliveryStatusUpdate(BaseModel):
    status: str = Field(
        pattern="^(scheduled|assigned|out_for_delivery|partially_delivered|delivered|failed|rescheduled|cancelled)$"
    )
    delivered_units: Optional[int] = Field(default=None, ge=0)
    notes: Optional[str] = None


class DeliveryAssignRequest(BaseModel):
    driver_id: str
    vehicle_id: Optional[str] = None
    notes: Optional[str] = None


class DeliveryRescheduleRequest(BaseModel):
    new_date: date
    time_window_start: Optional[str] = None
    time_window_end: Optional[str] = None
    reason: Optional[str] = None


class DeliveryAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    delivery_id: str
    driver_id: str
    vehicle_id: Optional[str]
    assigned_at: datetime
    status: str
    notes: Optional[str]


class DeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    delivery_number: str
    shipment_id: Optional[str]
    route_id: Optional[str]
    recipient_name: str
    recipient_phone: Optional[str]
    recipient_email: Optional[str]
    delivery_address: str
    city: Optional[str]
    country: str
    scheduled_date: date
    time_window_start: Optional[str]
    time_window_end: Optional[str]
    rescheduled_date: Optional[date]
    status: str
    total_units: int
    delivered_units: int
    customer_notified_at: Optional[datetime]
    notification_status: Optional[str]
    notes: Optional[str]
    assignments: list[DeliveryAssignmentResponse] = []
    created_at: datetime


class ProofOfDeliveryCreate(BaseModel):
    signed_by_name: str = Field(min_length=2, max_length=140)
    signature_data: Optional[str] = None
    photo_url: Optional[str] = Field(default=None, max_length=500)
    delivered_units: Optional[int] = Field(default=None, ge=0)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    is_simulated_gps: bool = False
    condition_status: str = Field(default="intact", pattern="^(intact|minor_damage|partial_shortage)$")
    notes: Optional[str] = None


class ProofOfDeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    delivery_id: str
    signed_by_name: str
    signature_data: Optional[str]
    photo_url: Optional[str]
    delivered_at: datetime
    latitude: Optional[float]
    longitude: Optional[float]
    is_simulated_gps: bool
    condition_status: str
    notes: Optional[str]


class DeliveryExceptionCreate(BaseModel):
    exception_type: str = Field(
        pattern="^(recipient_unavailable|address_issue|refused|damaged_in_transit|weather_delay|other)$"
    )
    severity: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    description: str = Field(min_length=3, max_length=1000)
    reschedule_date: Optional[date] = None


class DeliveryExceptionResolve(BaseModel):
    resolution_notes: str = Field(min_length=3, max_length=1000)


class DeliveryExceptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    delivery_id: str
    exception_type: str
    severity: str
    status: str
    auto_rescheduled: bool
    description: str
    resolution_notes: Optional[str]
    reported_at: datetime
    resolved_at: Optional[datetime]


class DeliveryPerformanceSummary(BaseModel):
    total_deliveries: int
    delivered_count: int
    partially_delivered_count: int
    failed_count: int
    rescheduled_count: int
    open_exceptions: int
    completion_rate_pct: float
