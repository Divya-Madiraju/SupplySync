"""Pydantic schemas for Customer Orders, Stock Allocation, Fulfillment & Order Analytics."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field


class CustomerOrderItemCreate(BaseModel):
    product_id: str
    quantity_ordered: int = Field(gt=0)
    unit_price: Optional[Decimal] = Field(default=None, ge=0)
    description: Optional[str] = Field(default=None, max_length=200)


class CustomerOrderCreate(BaseModel):
    order_number: str = Field(min_length=2, max_length=50)
    customer_name: str = Field(min_length=2, max_length=160)
    customer_email: Optional[str] = Field(default=None, max_length=255)
    destination_city: Optional[str] = Field(default=None, max_length=80)
    destination_country: str = Field(default="United States", max_length=80)
    warehouse_id: str
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    order_date: date
    requested_delivery_date: Optional[date] = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None
    auto_confirm: bool = False
    items: list[CustomerOrderItemCreate] = Field(min_length=1)


class CustomerOrderFulfillItem(BaseModel):
    order_item_id: str
    quantity: int = Field(gt=0)


class CustomerOrderFulfillRequest(BaseModel):
    items: list[CustomerOrderFulfillItem] = Field(default_factory=list)
    notes: Optional[str] = Field(default=None, max_length=300)


class CustomerOrderCancelRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)


class CustomerOrderCreateShipmentRequest(BaseModel):
    shipment_number: Optional[str] = Field(default=None, max_length=50)
    carrier_name: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = None


class CustomerOrderItemResponse(BaseModel):
    id: str
    customer_order_id: str
    product_id: str
    inventory_item_id: Optional[str]
    sku_snapshot: str
    description: str
    quantity_ordered: int
    quantity_allocated: int
    quantity_fulfilled: int
    unit_price: Decimal
    line_total: Decimal


class CustomerOrderResponse(BaseModel):
    id: str
    organization_id: str
    order_number: str
    customer_name: str
    customer_email: Optional[str]
    destination_city: Optional[str]
    destination_country: str
    warehouse_id: str
    linked_shipment_id: Optional[str]
    priority: str
    status: str
    order_date: date
    requested_delivery_date: Optional[date]
    currency: str
    total_amount: Decimal
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    items: list[CustomerOrderItemResponse] = Field(default_factory=list)


class OrderAnalyticsResponse(BaseModel):
    total_orders: int
    draft_orders: int
    confirmed_orders: int
    allocated_orders: int
    partially_fulfilled_orders: int
    fulfilled_orders: int
    cancelled_orders: int
    total_order_value: Decimal
    fulfilled_order_value: Decimal
    avg_order_value: Decimal
    allocation_rate_pct: float
    fulfillment_rate_pct: float
