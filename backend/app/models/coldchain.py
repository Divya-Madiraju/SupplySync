"""Cold Chain Management ORM models: profiles, temperature observations, and excursion alerts."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class ColdChainProfile(Base, TimestampMixin, TenantMixin):
    """Acceptable storage/transit temperature range for a cold-chain SKU."""

    __tablename__ = "cold_chain_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    min_temp_c: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    max_temp_c: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    target_humidity_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    monitoring_interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class TemperatureReading(Base, TenantMixin):
    """Temperature telemetry point for cold storage or transit (simulated readings clearly flagged)."""

    __tablename__ = "temperature_readings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    profile_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("cold_chain_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sensor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    temperature_c: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    humidity_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_excursion: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class TemperatureExcursionAlert(Base, TenantMixin):
    """Alert emitted when a cold-chain reading falls outside its ColdChainProfile thresholds."""

    __tablename__ = "temperature_excursion_alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    reading_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("temperature_readings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    profile_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("cold_chain_profiles.id", ondelete="SET NULL"), nullable=True
    )
    warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True
    )
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="warning")
    deviation_c: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    acknowledged_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
