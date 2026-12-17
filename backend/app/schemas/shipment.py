"""Pydantic schemas for Shipment Management."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ShipmentItemCreate(BaseModel):
    product_id: Optional[str] = None
    po_item_id: Optional[str] = None
    sku_snapshot: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=200)
    quantity_shipped: int = Field(gt=0)
    unit_weight_kg: Optional[Decimal] = Field(default=None, ge=0)
    lot_number: Optional[str] = Field(default=None, max_length=64)


class ShipmentItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    shipment_id: str
    product_id: Optional[str]
    po_item_id: Optional[str]
    sku_snapshot: str
    description: str
    quantity_shipped: int
    unit_weight_kg: Optional[Decimal]
    lot_number: Optional[str]


class ShipmentDocumentCreate(BaseModel):
    document_type: str = Field(default="bol", pattern="^(bol|packing_list|customs_invoice|awb|cmr|other)$")
    document_number: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=180)
    file_url: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = None


class ShipmentDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    shipment_id: str
    document_type: str
    document_number: str
    title: str
    file_url: Optional[str]
    issued_at: datetime
    notes: Optional[str]


class ShipmentCreate(BaseModel):
    shipment_number: Optional[str] = Field(default=None, max_length=50)
    purchase_order_id: Optional[str] = None
    goods_receipt_id: Optional[str] = None
    source_warehouse_id: Optional[str] = None
    destination_warehouse_id: Optional[str] = None
    origin_name: str = Field(min_length=2, max_length=160)
    origin_city: Optional[str] = Field(default=None, max_length=80)
    origin_country: str = Field(default="United States", max_length=80)
    origin_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    origin_lng: Optional[float] = Field(default=None, ge=-180, le=180)
    destination_name: str = Field(min_length=2, max_length=160)
    destination_city: Optional[str] = Field(default=None, max_length=80)
    destination_country: str = Field(default="United States", max_length=80)
    destination_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    destination_lng: Optional[float] = Field(default=None, ge=-180, le=180)
    carrier_name: Optional[str] = Field(default=None, max_length=120)
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    scheduled_dispatch_at: Optional[datetime] = None
    expected_delivery_at: Optional[datetime] = None
    total_volume_cbm: Decimal = Field(default=Decimal("0.0000"), ge=0)
    notes: Optional[str] = None
    items: list[ShipmentItemCreate] = Field(default_factory=list)


class ShipmentUpdate(BaseModel):
    carrier_name: Optional[str] = Field(default=None, max_length=120)
    priority: Optional[str] = Field(default=None, pattern="^(low|normal|high|urgent)$")
    status: Optional[str] = Field(
        default=None,
        pattern="^(draft|allocated|dispatched|in_transit|at_hub|out_for_delivery|delivered|delayed)$",
    )
    expected_delivery_at: Optional[datetime] = None
    estimated_delivery_at: Optional[datetime] = None
    notes: Optional[str] = None


class ShipmentCancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ShipmentFromSourceRequest(BaseModel):
    origin_name: str = Field(min_length=2, max_length=160)
    destination_name: str = Field(min_length=2, max_length=160)
    source_warehouse_id: Optional[str] = None
    destination_warehouse_id: Optional[str] = None
    carrier_name: Optional[str] = None
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    expected_delivery_at: Optional[datetime] = None


class ShipmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    shipment_number: str
    purchase_order_id: Optional[str]
    goods_receipt_id: Optional[str]
    source_warehouse_id: Optional[str]
    destination_warehouse_id: Optional[str]
    origin_name: str
    origin_city: Optional[str]
    origin_country: str
    origin_lat: Optional[float]
    origin_lng: Optional[float]
    destination_name: str
    destination_city: Optional[str]
    destination_country: str
    destination_lat: Optional[float]
    destination_lng: Optional[float]
    carrier_name: Optional[str]
    priority: str
    status: str
    scheduled_dispatch_at: Optional[datetime]
    actual_dispatch_at: Optional[datetime]
    expected_delivery_at: Optional[datetime]
    estimated_delivery_at: Optional[datetime]
    actual_delivery_at: Optional[datetime]
    total_weight_kg: Decimal
    total_volume_cbm: Decimal
    cancellation_reason: Optional[str]
    notes: Optional[str]
    items: list[ShipmentItemResponse] = []
    documents: list[ShipmentDocumentResponse] = []
    created_at: datetime
    updated_at: datetime


class TrackingEventCreate(BaseModel):
    event_type: str = Field(
        pattern="^(dispatched|checkpoint|hub_arrival|hub_departure|customs_hold|out_for_delivery|delivered|delay_reported)$"
    )
    status_snapshot: Optional[str] = Field(
        default=None,
        pattern="^(dispatched|in_transit|at_hub|out_for_delivery|delivered|delayed)$",
    )
    location_name: str = Field(min_length=2, max_length=160)
    city: Optional[str] = Field(default=None, max_length=80)
    country: Optional[str] = Field(default=None, max_length=80)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    event_timestamp: Optional[datetime] = None
    source: str = Field(default="manual", pattern="^(manual|simulated_gps)$")
    delay_minutes: int = Field(default=0, ge=0)
    estimated_delivery_at: Optional[datetime] = None
    description: Optional[str] = None


class SimulateGpsRequest(BaseModel):
    progress_pct: float = Field(ge=0.0, le=100.0)
    location_name: Optional[str] = None
    delay_minutes: int = Field(default=0, ge=0)


class TrackingEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    shipment_id: str
    event_type: str
    status_snapshot: str
    location_name: str
    city: Optional[str]
    country: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    event_timestamp: datetime
    source: str
    is_simulated: bool
    delay_minutes: int
    description: Optional[str]


class ShipmentTrackingSummaryResponse(BaseModel):
    shipment: ShipmentResponse
    is_delayed: bool
    total_delay_minutes: int
    latest_location: Optional[str]
    contains_simulated_gps: bool
    events: list[TrackingEventResponse]


class ShipmentMilestoneCreate(BaseModel):
    sequence_order: int = Field(default=1, ge=1)
    milestone_name: str = Field(min_length=2, max_length=120)
    milestone_type: str = Field(
        default="checkpoint",
        pattern="^(pickup|port_departure|customs_clearance|hub_transfer|out_for_delivery|delivery|checkpoint)$",
    )
    location_name: Optional[str] = Field(default=None, max_length=160)
    planned_at: Optional[datetime] = None
    notes: Optional[str] = None


class ShipmentMilestoneUpdate(BaseModel):
    status: str = Field(pattern="^(pending|completed|delayed|skipped)$")
    actual_at: Optional[datetime] = None
    notes: Optional[str] = None


class ShipmentMilestoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    shipment_id: str
    sequence_order: int
    milestone_name: str
    milestone_type: str
    location_name: Optional[str]
    planned_at: Optional[datetime]
    actual_at: Optional[datetime]
    status: str
    notes: Optional[str]


class ShipmentExceptionCreate(BaseModel):
    exception_type: str = Field(
        pattern="^(weather|customs_hold|carrier_delay|damaged_cargo|documentation_issue|capacity_shortage|other)$"
    )
    severity: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    description: str = Field(min_length=3, max_length=1000)


class ShipmentExceptionResolve(BaseModel):
    resolution_notes: str = Field(min_length=3, max_length=1000)


class ShipmentExceptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    shipment_id: str
    exception_type: str
    severity: str
    status: str
    reported_at: datetime
    resolved_at: Optional[datetime]
    description: str
    resolution_notes: Optional[str]
