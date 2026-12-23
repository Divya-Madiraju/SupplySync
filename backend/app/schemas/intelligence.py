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
