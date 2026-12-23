"""Pydantic schemas for AI/ML Intelligence Engines."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class DemandForecastRequest(BaseModel):
    product_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    region: Optional[str] = Field(default=None, max_length=80)
    granularity: str = Field(default="weekly", pattern="^(daily|weekly|monthly)$")
    horizon_periods: int = Field(default=8, ge=1, le=90)
    algorithm: str = Field(
        default="gradient_boosting_regressor",
        pattern="^(gradient_boosting_regressor|ridge_regression)$",
    )


class ForecastPeriodPoint(BaseModel):
    period_label: str
    period_start: date
    predicted_demand: float
    lower_bound: float
    upper_bound: float
    is_historical: bool = False
    actual_demand: Optional[float] = None


class DemandForecastResponse(BaseModel):
    id: str
    organization_id: str
    product_id: Optional[str]
    warehouse_id: Optional[str]
    region: Optional[str]
    granularity: str
    horizon_periods: int
    algorithm: str
    uses_synthetic_baseline: bool
    baseline_disclosure: str
    training_sample_count: int
    mae: float
    rmse: float
    mape_pct: float
    trend_direction: str
    seasonality_strength: float
    forecast_points: list[ForecastPeriodPoint]
    feature_importance: dict[str, float]
    metadata: dict[str, Any]
    created_at: datetime


class DelayPredictionRequest(BaseModel):
    shipment_id: Optional[str] = None
    carrier_name: str = Field(default="Standard Freight", max_length=120)
    origin_name: str = Field(default="Primary Warehouse", max_length=160)
    destination_name: str = Field(default="Regional Distribution Center", max_length=160)
    distance_km: float = Field(default=650.0, ge=1.0, le=25000.0)
    weight_kg: float = Field(default=1200.0, ge=0.1, le=500000.0)
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    carrier_historical_delay_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    exception_count: int = Field(default=0, ge=0, le=100)
    algorithm: str = Field(default="random_forest", pattern="^(random_forest|logistic_regression)$")


class DelayContributingFactor(BaseModel):
    feature: str
    impact_weight: float
    explanation: str


class DelayPredictionResponse(BaseModel):
    id: str
    organization_id: str
    shipment_id: Optional[str]
    carrier_name: str
    origin_name: str
    destination_name: str
    delay_probability: float
    predicted_delay_hours: float
    risk_tier: str
    confidence_score: float
    estimated_delivery_at: Optional[datetime]
    model_accuracy: float
    model_f1: float
    model_roc_auc: float
    uses_synthetic_training: bool
    contributing_factors: list[DelayContributingFactor]
    metadata: dict[str, Any]
    created_at: datetime
