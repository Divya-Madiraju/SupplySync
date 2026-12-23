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


class DelayPredictionRecord(Base, TenantMixin):
    """Persisted shipment delay classification prediction with confidence and explainability."""

    __tablename__ = "delay_prediction_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True
    )
    carrier_name: Mapped[str] = mapped_column(String(120), nullable=False)
    origin_name: Mapped[str] = mapped_column(String(160), nullable=False)
    destination_name: Mapped[str] = mapped_column(String(160), nullable=False)
    delay_probability: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_delay_hours: Mapped[float] = mapped_column(Float, nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_delivery_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    model_accuracy: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    model_f1: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    model_roc_auc: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    uses_synthetic_training: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    contributing_factors_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class RiskAssessmentRecord(Base, TenantMixin):
    """Explainable multi-factor supplier & supply chain vulnerability assessment."""

    __tablename__ = "risk_assessment_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    scope: Mapped[str] = mapped_column(String(24), nullable=False, default="supplier")
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    overall_risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    dimensions_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    mitigations_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    vulnerability_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AnomalyDetectionAlert(Base, TenantMixin):
    """Detected operational/financial anomaly alert with investigation workflow."""

    __tablename__ = "anomaly_detection_alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    domain: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    anomaly_type: Mapped[str] = mapped_column(String(48), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    detection_method: Mapped[str] = mapped_column(String(48), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    investigation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class SustainabilityReportRecord(Base, TenantMixin):
    """Persisted GHG emissions, fuel efficiency, and sustainable supplier scoring report."""

    __tablename__ = "sustainability_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_name: Mapped[str] = mapped_column(String(140), nullable=False)
    transport_co2e_kg: Mapped[float] = mapped_column(Float, nullable=False)
    warehouse_co2e_kg: Mapped[float] = mapped_column(Float, nullable=False)
    total_co2e_kg: Mapped[float] = mapped_column(Float, nullable=False)
    avg_fuel_efficiency_km_per_l: Mapped[float] = mapped_column(Float, nullable=False)
    methodology_disclosure: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
