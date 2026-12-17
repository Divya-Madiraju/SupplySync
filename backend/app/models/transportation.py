"""Transporter and transport contract ORM models."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid


class Transporter(Base, TimestampMixin, TenantMixin):
    """Third-party logistics carrier or transportation provider."""

    __tablename__ = "transporters"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_transporters_org_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    service_modes: Mapped[str] = mapped_column(String(120), nullable=False, default="road")
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="United States")
    city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    base_rate_per_km: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=Decimal("1.7500"))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    on_time_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("100.00"))
    rating: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, default=Decimal("5.00"))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    contracts: Mapped[list["TransportContract"]] = relationship(
        back_populates="transporter", cascade="all, delete-orphan"
    )


class TransportContract(Base, TimestampMixin, TenantMixin):
    """Commercial transportation SLA and freight rate contract."""

    __tablename__ = "transport_contracts"
    __table_args__ = (
        UniqueConstraint("organization_id", "contract_number", name="uq_transport_contracts_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    transporter_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contract_number: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    committed_capacity_shipments: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    rate_per_km: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    sla_on_time_target_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("95.00"))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    terms_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    transporter: Mapped["Transporter"] = relationship(back_populates="contracts")
