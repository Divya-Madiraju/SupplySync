"""Import/Export International Trade & Customs ORM models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class TradeShipmentRecord(Base, TimestampMixin, TenantMixin):
    """International import/export trade dossier linked optionally to shipment, supplier, or PO.

    Note: Tracks internal customs filing workflows and duty estimates without external government customs API integration.
    """

    __tablename__ = "trade_shipments"
    __table_args__ = (
        UniqueConstraint("organization_id", "trade_number", name="uq_trade_shipment_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trade_number: Mapped[str] = mapped_column(String(50), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False, default="import")
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    purchase_order_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True
    )
    origin_country: Mapped[str] = mapped_column(String(2), nullable=False, default="US")
    destination_country: Mapped[str] = mapped_column(String(2), nullable=False, default="US")
    port_of_loading: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    port_of_discharge: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    incoterm: Mapped[str] = mapped_column(String(16), nullable=False, default="FOB")
    hs_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    declared_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    duty_rate_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("0.00"))
    estimated_duty_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    other_charges_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    customs_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    broker_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    milestones: Mapped[list["CustomsMilestone"]] = relationship(
        back_populates="trade_shipment",
        cascade="all, delete-orphan",
        order_by="CustomsMilestone.occurred_at",
    )
    declarations: Mapped[list["CustomsDeclaration"]] = relationship(
        back_populates="trade_shipment", cascade="all, delete-orphan"
    )
    documents: Mapped[list["TradeDocument"]] = relationship(
        back_populates="trade_shipment", cascade="all, delete-orphan"
    )
    compliance_checks: Mapped[list["TradeComplianceCheck"]] = relationship(
        back_populates="trade_shipment", cascade="all, delete-orphan"
    )


class CustomsMilestone(Base, TenantMixin):
    """Operational customs clearance milestone for an import or export dossier."""

    __tablename__ = "customs_milestones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trade_shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trade_shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone_code: Mapped[str] = mapped_column(String(48), nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    trade_shipment: Mapped["TradeShipmentRecord"] = relationship(back_populates="milestones")


class CustomsDeclaration(Base, TimestampMixin, TenantMixin):
    """Internal customs declaration record for import/export dossiers (manual tracking)."""

    __tablename__ = "customs_declarations"
    __table_args__ = (
        UniqueConstraint("organization_id", "declaration_number", name="uq_customs_decl_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trade_shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trade_shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    declaration_number: Mapped[str] = mapped_column(String(60), nullable=False)
    filing_type: Mapped[str] = mapped_column(String(32), nullable=False, default="import_entry")
    customs_authority: Mapped[str] = mapped_column(String(120), nullable=False, default="Manual Filing Record")
    duty_assessed: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    tax_assessed: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="filed")
    is_external_integration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    filed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    trade_shipment: Mapped["TradeShipmentRecord"] = relationship(back_populates="declarations")


class TradeDocument(Base, TimestampMixin, TenantMixin):
    """Shipping & trade document (commercial invoice, packing list, certificate of origin, BL)."""

    __tablename__ = "trade_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trade_shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trade_shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(40), nullable=False)
    document_number: Mapped[str] = mapped_column(String(64), nullable=False)
    issuer_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    issue_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    file_uri: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    trade_shipment: Mapped["TradeShipmentRecord"] = relationship(back_populates="documents")


class TradeComplianceCheck(Base, TenantMixin):
    """International trade compliance screening (restricted party, dual-use HS, embargo)."""

    __tablename__ = "trade_compliance_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trade_shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trade_shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    checked_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    screening_type: Mapped[str] = mapped_column(String(40), nullable=False, default="restricted_party")
    jurisdiction: Mapped[str] = mapped_column(String(40), nullable=False, default="GLOBAL")
    result: Mapped[str] = mapped_column(String(24), nullable=False, default="clear")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    trade_shipment: Mapped["TradeShipmentRecord"] = relationship(back_populates="compliance_checks")
