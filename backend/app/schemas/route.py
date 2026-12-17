"""Pydantic schemas for Route Planning and Multi-Stop Sequencing."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class RouteStopCreate(BaseModel):
    location_name: str = Field(min_length=2, max_length=160)
    city: Optional[str] = Field(default=None, max_length=80)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    stop_type: str = Field(default="delivery", pattern="^(pickup|hub|delivery)$")
    demand_weight_kg: Decimal = Field(default=Decimal("0.00"), ge=0)
    service_duration_minutes: int = Field(default=20, ge=0, le=480)


class RouteStopResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    route_id: str
    sequence_order: int
    location_name: str
    city: Optional[str]
    latitude: float
    longitude: float
    stop_type: str
    demand_weight_kg: Decimal
    service_duration_minutes: int
    estimated_arrival_offset_min: int


class RouteCreate(BaseModel):
    route_code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    vehicle_id: Optional[str] = None
    origin_name: str = Field(min_length=2, max_length=160)
    origin_lat: float = Field(ge=-90, le=90)
    origin_lng: float = Field(ge=-180, le=180)
    destination_name: str = Field(min_length=2, max_length=160)
    destination_lat: float = Field(ge=-90, le=90)
    destination_lng: float = Field(ge=-180, le=180)
    rate_per_km: Decimal = Field(default=Decimal("1.85"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None
    stops: list[RouteStopCreate] = Field(default_factory=list)


class RouteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    route_code: str
    name: str
    vehicle_id: Optional[str]
    origin_name: str
    origin_lat: float
    origin_lng: float
    destination_name: str
    destination_lat: float
    destination_lng: float
    total_distance_km: Decimal
    estimated_duration_minutes: int
    estimated_cost: Decimal
    currency: str
    is_optimized: bool
    is_estimated_only: bool
    status: str
    notes: Optional[str]
    stops: list[RouteStopResponse] = []
    created_at: datetime


class RouteOptimizationResult(BaseModel):
    route: RouteResponse
    previous_distance_km: Decimal
    optimized_distance_km: Decimal
    distance_saved_km: Decimal
    previous_cost: Decimal
    optimized_cost: Decimal
    cost_saved: Decimal
    improvement_pct: float
    algorithm_used: str
    is_estimated_only: bool = True


class RouteComparisonItem(BaseModel):
    route_id: str
    route_code: str
    name: str
    stop_count: int
    total_distance_km: Decimal
    estimated_duration_minutes: int
    estimated_cost: Decimal
    currency: str
    is_optimized: bool
    is_estimated_only: bool
