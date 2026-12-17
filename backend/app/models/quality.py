"""Quality Control Management ORM models: inspections and checklists."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class QualityInspection(Base, TimestampMixin, TenantMixin):
    """Incoming goods, in-process, or pre-shipment quality control inspection."""

    __tablename__ = "quality_inspections"
    __table_args__ = (
        UniqueConstraint("organization_id", "inspection_number", name="uq_qc_insp_org_num"),
        Index("ix_qc_insp_org_disp", "organization_id", "disposition"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_number: Mapped[str] = mapped_column(String(50), nullable=False)
    inspection_type: Mapped[str] = mapped_column(String(32), nullable=False, default="incoming_goods")
    goods_receipt_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("goods_receipts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    purchase_order_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    product_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    lot_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    inspected_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accepted_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quality_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("100.00"))
    disposition: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    inspector_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    checklist_items: Mapped[list["InspectionChecklistItem"]] = relationship(
        back_populates="inspection", cascade="all, delete-orphan"
    )
    defects: Mapped[list["QualityDefect"]] = relationship(
        back_populates="inspection", cascade="all, delete-orphan"
    )


class InspectionChecklistItem(Base, TenantMixin):
    """Individual inspection criterion evaluated on a QualityInspection."""

    __tablename__ = "inspection_checklist_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("quality_inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    criterion_name: Mapped[str] = mapped_column(String(120), nullable=False)
    expected_spec: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    observed_value: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    inspection: Mapped["QualityInspection"] = relationship(back_populates="checklist_items")


class QualityDefect(Base, TimestampMixin, TenantMixin):
    """Non-conformance defect recorded against a QualityInspection."""

    __tablename__ = "quality_defects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("quality_inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    defect_code: Mapped[str] = mapped_column(String(48), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, default="functional")
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="minor")
    affected_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    quarantine_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    non_conformance_status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    inspection: Mapped["QualityInspection"] = relationship(back_populates="defects")


class CorrectiveActionRequest(Base, TimestampMixin, TenantMixin):
    """Corrective and Preventive Action (CAPA) workflow linked to quality issues."""

    __tablename__ = "corrective_action_requests"
    __table_args__ = (
        UniqueConstraint("organization_id", "capa_number", name="uq_capa_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    capa_number: Mapped[str] = mapped_column(String(50), nullable=False)
    inspection_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("quality_inspections.id", ondelete="SET NULL"), nullable=True, index=True
    )
    defect_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("quality_defects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    priority: Mapped[str] = mapped_column(String(24), nullable=False, default="high")
    root_cause_analysis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    action_plan: Mapped[str] = mapped_column(Text, nullable=False)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
