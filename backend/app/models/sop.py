"""ORM models for Sales & Operations Planning (S&OP) Disruption Scenario Simulator."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class ScenarioSimulation(Base, TimestampMixin, TenantMixin):
    """Configurable S&OP planning & disruption scenario definition."""

    __tablename__ = "scenario_simulations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    demand_delta_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    lead_time_delta_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    supplier_capacity_pct: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    warehouse_capacity_pct: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    inventory_shock_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    safety_stock_multiplier: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    procurement_cost_delta_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft", index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    results: Mapped[list["ScenarioSimulationResult"]] = relationship(
        back_populates="scenario",
        cascade="all, delete-orphan",
        order_by="ScenarioSimulationResult.executed_at.desc()",
    )


class ScenarioSimulationResult(Base, TimestampMixin, TenantMixin):
    """Immutable deterministic execution snapshot for an S&OP scenario."""

    __tablename__ = "scenario_simulation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    scenario_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scenario_simulations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    baseline_daily_demand: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    projected_daily_demand: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    projected_total_demand: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    available_inventory_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    effective_safety_stock_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    projected_inventory_runway_days: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    stockout_risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    stockout_risk_tier: Mapped[str] = mapped_column(String(20), nullable=False, default="low")
    recommended_procurement_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    supplier_disruption_impact_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    projected_warehouse_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_mitigation_cost: Mapped[Decimal] = mapped_column(
        Numeric(16, 2), nullable=False, default=Decimal("0.00")
    )
    methodology_note: Mapped[str] = mapped_column(Text, nullable=False)
    sku_impacts_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    recommendations_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

    scenario: Mapped[ScenarioSimulation] = relationship(back_populates="results")
