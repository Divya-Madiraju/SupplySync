"""Delivery management and driver assignment ORM models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class Delivery(Base, TimestampMixin, TenantMixin):
    """Last-mile or customer delivery scheduled against a shipment or route."""

    __tablename__ = "deliveries"
    __table_args__ = (
        UniqueConstraint("organization_id", "delivery_number", name="uq_deliveries_org_num"),
        Index("ix_deliveries_org_status", "organization_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    delivery_number: Mapped[str] = mapped_column(String(50), nullable=False)
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    route_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="SET NULL"), nullable=True
    )
    recipient_name: Mapped[str] = mapped_column(String(160), nullable=False)
    recipient_phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    recipient_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    delivery_address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="United States")
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    time_window_start: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    time_window_end: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    rescheduled_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="scheduled")
    total_units: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    delivered_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    customer_notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notification_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    assignments: Mapped[list["DeliveryAssignment"]] = relationship(
        back_populates="delivery", cascade="all, delete-orphan"
    )


class DeliveryAssignment(Base, TimestampMixin, TenantMixin):
    """Driver and vehicle assignment for a delivery."""

    __tablename__ = "delivery_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    delivery_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("deliveries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    driver_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("drivers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    vehicle_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    delivery: Mapped["Delivery"] = relationship(back_populates="assignments")
