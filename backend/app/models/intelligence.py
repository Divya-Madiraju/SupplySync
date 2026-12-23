"""AI/ML Intelligence ORM models: Demand Forecasting, Delay Prediction, and Risk Scoring."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, generate_uuid, utc_now


class DemandForecastResult(Base, TenantMixin):
    """Persisted ML demand forecast run with validation metrics and synthetic baseline flag."""

    __tablename__ = "demand_forecast_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    product_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    region: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    granularity: Mapped[str] = mapped_column(String(20), nullable=False, default="weekly")
    horizon_periods: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    algorithm: Mapped[str] = mapped_column(
        String(64), nullable=False, default="gradient_boosting_regressor"
    )
    uses_synthetic_baseline: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    training_sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mae: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rmse: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mape_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    trend_direction: Mapped[str] = mapped_column(String(20), nullable=False, default="stable")
    seasonality_strength: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    forecast_points_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    feature_notes_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
