"""Pydantic schemas for Product Traceability and Batch Lineage."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TraceabilityEventCreate(BaseModel):
    stage: str = Field(
        pattern="^(manufactured|received|stored|transferred|dispatched|delivered|returned|recalled)$"
    )
    location_name: str = Field(min_length=2, max_length=160)
    warehouse_id: Optional[str] = None
    shipment_id: Optional[str] = None
    notes: Optional[str] = None


class TraceabilityEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    batch_id: str
    stage: str
    location_name: str
    warehouse_id: Optional[str]
    shipment_id: Optional[str]
    occurred_at: datetime
    notes: Optional[str]


class BatchOriginCreate(BaseModel):
    batch_number: Optional[str] = Field(default=None, max_length=64)
    lot_number: Optional[str] = Field(default=None, max_length=64)
    product_id: str
    supplier_id: Optional[str] = None
    purchase_order_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    origin_country: str = Field(default="US", min_length=2, max_length=2)
    origin_facility: Optional[str] = Field(default=None, max_length=160)
    manufactured_date: Optional[date] = None
    expiry_date: Optional[date] = None
    quantity_produced: int = Field(default=1, ge=1)
    notes: Optional[str] = None


class BatchOriginResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    batch_number: str
    lot_number: Optional[str]
    product_id: str
    supplier_id: Optional[str]
    purchase_order_id: Optional[str]
    warehouse_id: Optional[str]
    inventory_item_id: Optional[str]
    origin_country: str
    origin_facility: Optional[str]
    manufactured_date: Optional[date]
    expiry_date: Optional[date]
    quantity_produced: int
    status: str
    notes: Optional[str]
    events: list[TraceabilityEventResponse] = []
    created_at: datetime


class BatchLineageReportResponse(BaseModel):
    batch: BatchOriginResponse
    product_sku: str
    product_name: str
    supplier_name: Optional[str] = None
    warehouse_name: Optional[str] = None
    inventory_on_hand: Optional[int] = None
    linked_shipments: list[str] = []


class RecallNotificationCreate(BaseModel):
    recipient_type: str = Field(
        default="warehouse", pattern="^(warehouse|customer|supplier|regulator)$"
    )
    recipient_name: str = Field(min_length=2, max_length=160)
    channel: str = Field(default="in_app", pattern="^(in_app|email)$")


class RecallNotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    recall_id: str
    recipient_type: str
    recipient_name: str
    channel: str
    acknowledged: bool
    sent_at: datetime


class RecallBatchImpactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    recall_id: str
    batch_id: str
    affected_quantity: int
    quarantined: bool
    disposition_status: str


class ProductRecallCreate(BaseModel):
    recall_number: Optional[str] = Field(default=None, max_length=50)
    title: str = Field(min_length=3, max_length=200)
    product_id: str
    severity: str = Field(default="class_ii", pattern="^(class_i|class_ii|class_iii|voluntary)$")
    reason: str = Field(min_length=5)
    batch_ids: list[str] = Field(default_factory=list)


class RecallResolveRequest(BaseModel):
    resolution_summary: str = Field(min_length=5)


class ProductRecallResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    recall_number: str
    title: str
    product_id: str
    severity: str
    reason: str
    status: str
    initiated_by_user_id: Optional[str]
    initiated_at: datetime
    resolved_at: Optional[datetime]
    resolution_summary: Optional[str]
    affected_batches: list[RecallBatchImpactResponse] = []
    notifications: list[RecallNotificationResponse] = []
