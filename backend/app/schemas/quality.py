"""Pydantic schemas for Quality Control Inspections."""

from __future__ import annotations

from datetime import date, datetime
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


class QualityDefectCreate(BaseModel):
    defect_code: str = Field(min_length=2, max_length=48)
    category: str = Field(
        default="functional",
        pattern="^(dimensional|cosmetic|functional|contamination|packaging|documentation)$",
    )
    severity: str = Field(default="minor", pattern="^(minor|major|critical)$")
    affected_quantity: int = Field(default=1, gt=0)
    quarantine_required: bool = False
    description: str = Field(min_length=3, max_length=1000)
    root_cause: Optional[str] = None


class QualityDefectUpdate(BaseModel):
    non_conformance_status: Optional[str] = Field(
        default=None, pattern="^(open|contained|closed)$"
    )
    root_cause: Optional[str] = None


class QualityDefectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    inspection_id: str
    defect_code: str
    category: str
    severity: str
    affected_quantity: int
    quarantine_required: bool
    non_conformance_status: str
    description: str
    root_cause: Optional[str]
    created_at: datetime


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
    defects: list[QualityDefectResponse] = []
    created_at: datetime


class SupplierQualityScorecard(BaseModel):
    supplier_id: str
    supplier_name: str
    total_inspections: int
    total_inspected_units: int
    total_rejected_units: int
    defect_rate_pct: Decimal
    average_quality_score: Decimal
    open_defects: int
    critical_defects: int


class QualityAuditReport(BaseModel):
    total_inspections: int
    accepted_inspections: int
    partially_accepted_inspections: int
    rejected_inspections: int
    overall_acceptance_rate_pct: Decimal
    total_defects: int
    open_defects: int
    critical_defects: int
    defects_by_category: dict[str, int]


class CorrectiveActionCreate(BaseModel):
    capa_number: Optional[str] = Field(default=None, max_length=50)
    inspection_id: Optional[str] = None
    defect_id: Optional[str] = None
    supplier_id: Optional[str] = None
    title: str = Field(min_length=3, max_length=180)
    priority: str = Field(default="high", pattern="^(low|medium|high|critical)$")
    root_cause_analysis: Optional[str] = None
    action_plan: str = Field(min_length=5, max_length=2000)
    due_date: Optional[date] = None


class CorrectiveActionUpdate(BaseModel):
    status: Optional[str] = Field(
        default=None, pattern="^(open|in_progress|verification_pending|closed)$"
    )
    root_cause_analysis: Optional[str] = None
    action_plan: Optional[str] = None


class CorrectiveActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    capa_number: str
    inspection_id: Optional[str]
    defect_id: Optional[str]
    supplier_id: Optional[str]
    title: str
    priority: str
    root_cause_analysis: Optional[str]
    action_plan: str
    due_date: Optional[date]
    status: str
    verified_at: Optional[datetime]
    created_at: datetime
