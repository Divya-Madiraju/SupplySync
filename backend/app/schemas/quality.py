"""Pydantic schemas for Quality Control Inspections."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ChecklistItemCreate(BaseModel):
    criterion_name: str = Field(min_length=2, max_length=120)
    expected_spec: Optional[str] = Field(default=None, max_length=160)
    observed_value: Optional[str] = Field(default=None, max_length=160)
    passed: bool = True
    notes: Optional[str] = None


class ChecklistItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    inspection_id: str
    criterion_name: str
    expected_spec: Optional[str]
    observed_value: Optional[str]
    passed: bool
    notes: Optional[str]


class QualityInspectionCreate(BaseModel):
    inspection_number: Optional[str] = Field(default=None, max_length=50)
    inspection_type: str = Field(
        default="incoming_goods",
        pattern="^(incoming_goods|in_process|pre_shipment|random_audit)$",
    )
    goods_receipt_id: Optional[str] = None
    purchase_order_id: Optional[str] = None
    supplier_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    product_id: Optional[str] = None
    lot_number: Optional[str] = Field(default=None, max_length=64)
    inspected_quantity: int = Field(gt=0)
    accepted_quantity: int = Field(ge=0)
    rejected_quantity: int = Field(ge=0)
    notes: Optional[str] = None
    checklist_items: list[ChecklistItemCreate] = Field(default_factory=list)


class QualityInspectionUpdate(BaseModel):
    accepted_quantity: Optional[int] = Field(default=None, ge=0)
    rejected_quantity: Optional[int] = Field(default=None, ge=0)
    disposition: Optional[str] = Field(
        default=None, pattern="^(pending|accepted|partially_accepted|rejected)$"
    )
    notes: Optional[str] = None


class QualityInspectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    inspection_number: str
    inspection_type: str
    goods_receipt_id: Optional[str]
    purchase_order_id: Optional[str]
    supplier_id: Optional[str]
    warehouse_id: Optional[str]
    product_id: Optional[str]
    lot_number: Optional[str]
    inspected_quantity: int
    accepted_quantity: int
    rejected_quantity: int
    quality_score: Decimal
    disposition: str
    inspector_user_id: Optional[str]
    inspected_at: datetime
    notes: Optional[str]
    checklist_items: list[ChecklistItemResponse] = []
    created_at: datetime
