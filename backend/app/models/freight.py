"""Freight rates and transportation expense ORM models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid


class FreightRate(Base, TimestampMixin, TenantMixin):
    """Contracted or tariff freight rate card."""

    __tablename__ = "freight_rates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    transporter_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True, index=True
    )
    rate_name: Mapped[str] = mapped_column(String(140), nullable=False)
    origin_region: Mapped[str] = mapped_column(String(80), nullable=False)
    destination_region: Mapped[str] = mapped_column(String(80), nullable=False)
    transport_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="road")
    base_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    rate_per_km: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    rate_per_kg: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=Decimal("0.0000"))
    fuel_surcharge_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    effective_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class TransportationExpense(Base, TimestampMixin, TenantMixin):
    """Operational freight/transport expense (fuel, tolls, customs, detention)."""

    __tablename__ = "transportation_expenses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    vehicle_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    expense_type: Mapped[str] = mapped_column(String(32), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    distance_km: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class FreightInvoice(Base, TimestampMixin, TenantMixin):
    """Carrier freight invoice audited against estimated shipment freight cost."""

    __tablename__ = "freight_invoices"
    __table_args__ = (
        UniqueConstraint("organization_id", "invoice_number", name="uq_freight_invoices_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    invoice_number: Mapped[str] = mapped_column(String(64), nullable=False)
    transporter_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True, index=True
    )
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    estimated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    billed_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    variance_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    audit_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    payment_reference: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
