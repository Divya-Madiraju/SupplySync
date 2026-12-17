"""Supplier management ORM models: profiles, contacts, contracts, and performance records."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid


class Supplier(Base, TimestampMixin, TenantMixin):
    """Registered supplier master record with lifecycle, risk, and payment metadata."""

    __tablename__ = "suppliers"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_suppliers_org_code"),
        Index("ix_suppliers_org_status", "organization_id", "onboarding_status", "risk_level"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="General")
    tier: Mapped[str] = mapped_column(String(24), nullable=False, default="tier_1")
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="United States")
    city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    tax_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    payment_terms: Mapped[str] = mapped_column(String(40), nullable=False, default="NET_30")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    onboarding_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified")
    risk_level: Mapped[str] = mapped_column(String(24), nullable=False, default="low")
    compliance_status: Mapped[str] = mapped_column(String(32), nullable=False, default="compliant")
    overall_rating: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    contacts: Mapped[list["SupplierContact"]] = relationship(
        back_populates="supplier", cascade="all, delete-orphan"
    )
    contracts: Mapped[list["SupplierContract"]] = relationship(
        back_populates="supplier", cascade="all, delete-orphan"
    )
    performance_records: Mapped[list["SupplierPerformanceRecord"]] = relationship(
        back_populates="supplier", cascade="all, delete-orphan"
    )


class SupplierContact(Base, TimestampMixin, TenantMixin):
    """Point of contact associated with a supplier."""

    __tablename__ = "supplier_contacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    supplier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role_title: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    supplier: Mapped["Supplier"] = relationship(back_populates="contacts")


class SupplierContract(Base, TimestampMixin, TenantMixin):
    """Commercial and SLA contract with a supplier."""

    __tablename__ = "supplier_contracts"
    __table_args__ = (
        UniqueConstraint("organization_id", "contract_number", name="uq_supplier_contracts_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    supplier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contract_number: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    contract_value: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False, default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    sla_on_time_target_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("95.00"))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    terms_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="master_supply")
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    approved_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    renewal_notice_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    auto_renew: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    risk_level: Mapped[str] = mapped_column(String(24), nullable=False, default="low")
    parent_contract_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("supplier_contracts.id", ondelete="SET NULL"), nullable=True
    )

    supplier: Mapped["Supplier"] = relationship(back_populates="contracts")
    versions: Mapped[list["ContractVersion"]] = relationship(
        back_populates="contract", cascade="all, delete-orphan"
    )
    documents: Mapped[list["ContractDocument"]] = relationship(
        back_populates="contract", cascade="all, delete-orphan"
    )
    audit_events: Mapped[list["ContractAuditEvent"]] = relationship(
        back_populates="contract", cascade="all, delete-orphan"
    )
    slas: Mapped[list["ContractSLA"]] = relationship(
        back_populates="contract", cascade="all, delete-orphan"
    )
    sla_metrics: Mapped[list["ContractSLAMetric"]] = relationship(
        back_populates="contract", cascade="all, delete-orphan"
    )


class SupplierPerformanceRecord(Base, TimestampMixin, TenantMixin):
    """Periodic supplier performance scorecard evaluation."""

    __tablename__ = "supplier_performance_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    supplier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evaluation_period: Mapped[str] = mapped_column(String(32), nullable=False)
    on_time_delivery_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    defect_rate_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    fulfillment_rate_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    avg_delay_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("0.00"))
    responsiveness_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    cost_competitiveness_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    composite_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    supplier: Mapped["Supplier"] = relationship(back_populates="performance_records")
