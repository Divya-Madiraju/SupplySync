"""Pydantic schemas for S&OP Scenario Planning & Disruption Simulator."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

ScenarioType = Literal[
    "demand_increase",
    "demand_decrease",
    "supplier_lead_time_disruption",
    "supplier_capacity_reduction",
    "warehouse_capacity_constraint",
    "inventory_shortage",
    "safety_stock_adjustment",
    "procurement_cost_change",
]


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    scenario_type: ScenarioType
    horizon_days: int = Field(default=30, ge=7, le=365)
    demand_delta_pct: float = Field(default=0.0, ge=-90.0, le=300.0)
    lead_time_delta_days: int = Field(default=0, ge=-14, le=120)
    supplier_capacity_pct: float = Field(default=100.0, ge=0.0, le=150.0)
    warehouse_capacity_pct: float = Field(default=100.0, ge=10.0, le=150.0)
    inventory_shock_pct: float = Field(default=0.0, ge=-95.0, le=100.0)
    safety_stock_multiplier: float = Field(default=1.0, ge=0.2, le=5.0)
    procurement_cost_delta_pct: float = Field(default=0.0, ge=-50.0, le=300.0)
    notes: Optional[str] = None
    auto_execute: bool = False


class ScenarioSkuImpact(BaseModel):
    product_id: str
    sku: str
    available_units: int
    safety_stock_target: int
    projected_demand_units: int
    runway_days: float
    shortfall_units: int


class ScenarioResultResponse(BaseModel):
    id: str
    scenario_id: str
    executed_at: datetime
    baseline_daily_demand: float
    projected_daily_demand: float
    projected_total_demand: float
    available_inventory_units: int
    effective_safety_stock_units: int
    projected_inventory_runway_days: float
    stockout_risk_score: float
    stockout_risk_tier: str
    recommended_procurement_units: int
    supplier_disruption_impact_score: float
    projected_warehouse_utilization_pct: float
    estimated_mitigation_cost: Decimal
    methodology_note: str
    sku_impacts: list[ScenarioSkuImpact] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class ScenarioResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    scenario_type: str
    horizon_days: int
    demand_delta_pct: float
    lead_time_delta_days: int
    supplier_capacity_pct: float
    warehouse_capacity_pct: float
    inventory_shock_pct: float
    safety_stock_multiplier: float
    procurement_cost_delta_pct: float
    status: str
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    latest_result: Optional[ScenarioResultResponse] = None


class ScenarioComparisonItem(BaseModel):
    scenario_id: str
    name: str
    scenario_type: str
    projected_total_demand: float
    projected_inventory_runway_days: float
    stockout_risk_tier: str
    recommended_procurement_units: int
    estimated_mitigation_cost: Decimal
    projected_warehouse_utilization_pct: float


class ScenarioComparisonResponse(BaseModel):
    scenarios: list[ScenarioComparisonItem]
