"""Pydantic schemas for Reverse Logistics & Returns Management."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ReturnItemCreate(BaseModel):
    product_id: Optional[str] = None
    sku_snapshot: str = Field(min_length=1, max_length=64)
    lot_number: Optional[str] = Field(default=None, max_length=64)
    quantity_returned: int = Field(default=1, gt=0)
    condition_reported: str = Field(
        default="damaged", pattern="^(intact|damaged|defective|unusable)$"
    )


class ReturnItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rma_id: str
    product_id: Optional[str]
    sku_snapshot: str
    lot_number: Optional[str]
    quantity_returned: int
    condition_reported: str
    disposition: str


class ReturnAuthorizationCreate(BaseModel):
    rma_number: Optional[str] = Field(default=None, max_length=50)
    shipment_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    supplier_id: Optional[str] = None
    return_type: str = Field(
        default="customer_return",
        pattern="^(customer_return|supplier_rma|warranty_claim|recall_return)$",
    )
    reason_code: str = Field(
        default="defective",
        pattern="^(damaged_in_transit|defective|wrong_item|excess_stock|expired|other)$",
    )
    estimated_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None
    items: list[ReturnItemCreate] = Field(default_factory=list)


class ReturnAuthorizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    rma_number: str
    shipment_id: Optional[str]
    return_shipment_id: Optional[str]
    warehouse_id: Optional[str]
    supplier_id: Optional[str]
    return_type: str
    reason_code: str
    status: str
    estimated_cost: Decimal
    actual_cost: Decimal
    currency: str
    requested_at: datetime
    approved_at: Optional[datetime]
    notes: Optional[str]
    items: list[ReturnItemResponse] = []
    created_at: datetime


class RmaApproveRequest(BaseModel):
    create_return_shipment: bool = False
    origin_name: Optional[str] = Field(default=None, max_length=160)
    destination_name: Optional[str] = Field(default=None, max_length=160)
    carrier_name: Optional[str] = Field(default=None, max_length=120)


class RmaRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class RmaReplacementRequest(BaseModel):
    origin_name: str = Field(default="Distribution Hub", max_length=160)
    destination_name: str = Field(default="Customer Site", max_length=160)
    carrier_name: Optional[str] = Field(default=None, max_length=120)
    actual_cost: Optional[Decimal] = Field(default=None, ge=0)


class ReturnInspectionCreate(BaseModel):
    return_item_id: Optional[str] = None
    inspected_condition: str = Field(
        default="resalable",
        pattern="^(resalable|repairable|refurbishable|damaged_beyond_repair|scrap)$",
    )
    recommended_disposition: str = Field(
        default="restock",
        pattern="^(restock|repair|refurbish|dispose|replace)$",
    )
    restock_quantity: int = Field(default=0, ge=0)
    notes: Optional[str] = None


class ReturnInspectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rma_id: str
    return_item_id: Optional[str]
    inspector_user_id: Optional[str]
    inspected_condition: str
    recommended_disposition: str
    restock_quantity: int
    notes: Optional[str]
    inspected_at: datetime


class RepairOrderCreate(BaseModel):
    rma_id: str
    return_item_id: Optional[str] = None
    work_type: str = Field(default="repair", pattern="^(repair|refurbish)$")
    quantity: int = Field(default=1, ge=1)
    repair_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    restock_on_complete: bool = True
    notes: Optional[str] = None


class RepairOrderComplete(BaseModel):
    outcome: str = Field(default="repaired", pattern="^(repaired|refurbished|scrap)$")
    repair_cost: Optional[Decimal] = Field(default=None, ge=0)
    notes: Optional[str] = None


class RepairOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rma_id: str
    return_item_id: Optional[str]
    assigned_user_id: Optional[str]
    order_number: str
    work_type: str
    status: str
    quantity: int
    repair_cost: Decimal
    restock_on_complete: bool
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class DisposalRecordCreate(BaseModel):
    rma_id: str
    return_item_id: Optional[str] = None
    disposal_method: str = Field(
        default="recycle", pattern="^(recycle|scrap|hazmat_disposal|donate)$"
    )
    quantity: int = Field(default=1, ge=1)
    disposal_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    salvage_value: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: Optional[str] = None


class DisposalRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rma_id: str
    return_item_id: Optional[str]
    approved_by_user_id: Optional[str]
    disposal_number: str
    disposal_method: str
    quantity: int
    disposal_cost: Decimal
    salvage_value: Decimal
    status: str
    disposed_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class ReverseLogisticsAnalyticsResponse(BaseModel):
    total_rmas: int
    open_rmas: int
    completed_rmas: int
    rejected_rmas: int
    total_estimated_cost: Decimal
    total_actual_cost: Decimal
    total_repair_cost: Decimal
    total_disposal_cost: Decimal
    total_salvage_value: Decimal
    net_reverse_cost: Decimal
    return_rate_by_reason: dict[str, int]
    dispositions: dict[str, int]
