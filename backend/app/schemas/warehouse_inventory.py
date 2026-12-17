"""Pydantic schemas for Warehouse Management (WMS) and Inventory Control."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class WarehouseCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    region: str = Field(default="North America", max_length=80)
    country: str = Field(default="United States", max_length=80)
    city: Optional[str] = Field(default=None, max_length=80)
    address: Optional[str] = Field(default=None, max_length=255)
    total_capacity_units: int = Field(default=10000, gt=0)
    supports_cold_chain: bool = False


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    code: str
    name: str
    region: str
    country: str
    city: Optional[str]
    address: Optional[str]
    total_capacity_units: int
    occupied_units: int
    supports_cold_chain: bool
    is_active: bool
    utilization_pct: float = 0.0
    created_at: datetime


class StorageBinCreate(BaseModel):
    bin_code: str = Field(min_length=1, max_length=40)
    zone: str = Field(default="A", max_length=40)
    aisle: Optional[str] = Field(default=None, max_length=20)
    rack: Optional[str] = Field(default=None, max_length=20)
    bin_type: str = Field(default="standard", pattern="^(standard|cold_storage|hazmat|staging)$")
    capacity_units: int = Field(default=500, gt=0)


class StorageBinResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    warehouse_id: str
    bin_code: str
    zone: str
    aisle: Optional[str]
    rack: Optional[str]
    bin_type: str
    capacity_units: int
    occupied_units: int
    is_active: bool


class WarehouseTaskCreate(BaseModel):
    task_type: str = Field(pattern="^(receiving|putaway|picking|packing|dispatch|cycle_count)$")
    reference_code: str = Field(min_length=2, max_length=64)
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    notes: Optional[str] = None


class WarehouseTaskUpdate(BaseModel):
    status: str = Field(pattern="^(pending|in_progress|completed)$")


class WarehouseTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    warehouse_id: str
    task_type: str
    reference_code: str
    priority: str
    status: str
    assigned_to_user_id: Optional[str]
    notes: Optional[str]
    created_at: datetime


class InventoryCreateOrAdjust(BaseModel):
    warehouse_id: str
    bin_id: Optional[str] = None
    product_id: str
    lot_number: Optional[str] = Field(default=None, max_length=64)
    expiry_date: Optional[date] = None
    quantity_delta: int
    movement_type: str = Field(
        default="adjustment",
        pattern="^(receipt|putaway|pick|pack|dispatch|adjustment|reconciliation)$",
    )
    reorder_point: Optional[int] = Field(default=None, ge=0)
    safety_stock: Optional[int] = Field(default=None, ge=0)
    max_stock_level: Optional[int] = Field(default=None, gt=0)
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    notes: Optional[str] = None


class InventoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    warehouse_id: str
    bin_id: Optional[str]
    product_id: str
    lot_number: Optional[str]
    expiry_date: Optional[date]
    quantity_on_hand: int
    quantity_reserved: int
    quantity_available: int = 0
    reorder_point: int
    safety_stock: int
    max_stock_level: int
    unit_cost: Decimal
    stock_status: str = "healthy"
    updated_at: datetime


class StockMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    inventory_item_id: str
    warehouse_id: str
    product_id: str
    movement_type: str
    quantity_delta: int
    balance_after: int
    reference_type: Optional[str]
    reference_id: Optional[str]
    notes: Optional[str]
    created_at: datetime


class InventoryTransferCreate(BaseModel):
    transfer_number: str = Field(min_length=2, max_length=50)
    source_warehouse_id: str
    destination_warehouse_id: str
    product_id: str
    quantity: int = Field(gt=0)
    notes: Optional[str] = None


class InventoryTransferResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    transfer_number: str
    source_warehouse_id: str
    destination_warehouse_id: str
    product_id: str
    quantity: int
    status: str
    completed_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class InventoryValuationSummary(BaseModel):
    total_skus_stocked: int
    total_units_on_hand: int
    total_inventory_value: Decimal
    low_stock_count: int
    out_of_stock_count: int
    overstock_count: int
