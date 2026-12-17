"""Pydantic schemas for product categories and SKU master catalog."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ProductCategoryCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    parent_id: Optional[str] = None


class ProductCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    code: str
    name: str
    description: Optional[str]
    parent_id: Optional[str]
    is_active: bool
    created_at: datetime


class ProductCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=180)
    description: Optional[str] = None
    category_id: Optional[str] = None
    unit_of_measure: str = Field(default="EA", min_length=1, max_length=24)
    unit_cost: Decimal = Field(default=Decimal("0"), ge=0)
    unit_price: Decimal = Field(default=Decimal("0"), ge=0)
    weight_kg: Optional[Decimal] = Field(default=None, ge=0)
    volume_cbm: Optional[Decimal] = Field(default=None, ge=0)
    lead_time_days: int = Field(default=7, ge=0, le=3650)
    reorder_point: int = Field(default=20, ge=0)
    safety_stock: int = Field(default=10, ge=0)
    is_cold_chain: bool = False
    is_hazardous: bool = False
    requires_batch_tracking: bool = False


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    description: Optional[str] = None
    category_id: Optional[str] = None
    unit_of_measure: Optional[str] = Field(default=None, min_length=1, max_length=24)
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    unit_price: Optional[Decimal] = Field(default=None, ge=0)
    weight_kg: Optional[Decimal] = Field(default=None, ge=0)
    volume_cbm: Optional[Decimal] = Field(default=None, ge=0)
    lead_time_days: Optional[int] = Field(default=None, ge=0, le=3650)
    reorder_point: Optional[int] = Field(default=None, ge=0)
    safety_stock: Optional[int] = Field(default=None, ge=0)
    is_cold_chain: Optional[bool] = None
    is_hazardous: Optional[bool] = None
    requires_batch_tracking: Optional[bool] = None
    is_active: Optional[bool] = None


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    category_id: Optional[str]
    sku: str
    name: str
    description: Optional[str]
    unit_of_measure: str
    unit_cost: Decimal
    unit_price: Decimal
    weight_kg: Optional[Decimal]
    volume_cbm: Optional[Decimal]
    lead_time_days: int
    reorder_point: int
    safety_stock: int
    is_cold_chain: bool
    is_hazardous: bool
    requires_batch_tracking: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
