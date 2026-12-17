"""Reverse Logistics ORM models: RMAs and return line items."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class ReturnAuthorization(Base, TimestampMixin, TenantMixin):
    """Return Merchandise Authorization (RMA) tracking reverse logistics flow."""

    __tablename__ = "return_authorizations"
    __table_args__ = (
        UniqueConstraint("organization_id", "rma_number", name="uq_rma_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    rma_number: Mapped[str] = mapped_column(String(50), nullable=False)
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    return_shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True
    )
    warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    return_type: Mapped[str] = mapped_column(String(32), nullable=False, default="customer_return")
    reason_code: Mapped[str] = mapped_column(String(48), nullable=False, default="defective")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="requested")
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    actual_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    items: Mapped[list["ReturnItem"]] = relationship(
        back_populates="rma", cascade="all, delete-orphan"
    )
    inspections: Mapped[list["ReturnInspection"]] = relationship(
        back_populates="rma", cascade="all, delete-orphan"
    )
    repairs: Mapped[list["RepairRefurbishmentOrder"]] = relationship(
        back_populates="rma", cascade="all, delete-orphan"
    )
    disposals: Mapped[list["DisposalRecord"]] = relationship(
        back_populates="rma", cascade="all, delete-orphan"
    )


class ReturnItem(Base, TenantMixin):
    """Line item returned under an RMA with condition and disposition tracking."""

    __tablename__ = "return_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    rma_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("return_authorizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sku_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    lot_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    quantity_returned: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    condition_reported: Mapped[str] = mapped_column(String(32), nullable=False, default="damaged")
    disposition: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    rma: Mapped["ReturnAuthorization"] = relationship(back_populates="items")


class ReturnInspection(Base, TenantMixin):
    """Inspection of returned goods determining restock, repair, refurbish, or disposal."""

    __tablename__ = "return_inspections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    rma_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("return_authorizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    return_item_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("return_items.id", ondelete="SET NULL"), nullable=True
    )
    inspector_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    inspected_condition: Mapped[str] = mapped_column(String(32), nullable=False, default="resalable")
    recommended_disposition: Mapped[str] = mapped_column(String(32), nullable=False, default="restock")
    restock_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    rma: Mapped["ReturnAuthorization"] = relationship(back_populates="inspections")


class RepairRefurbishmentOrder(Base, TimestampMixin, TenantMixin):
    """Work order for repairing or refurbishing returned inventory items."""

    __tablename__ = "repair_refurbishment_orders"
    __table_args__ = (
        UniqueConstraint("organization_id", "order_number", name="uq_repair_order_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    rma_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("return_authorizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    return_item_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("return_items.id", ondelete="SET NULL"), nullable=True
    )
    assigned_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    order_number: Mapped[str] = mapped_column(String(50), nullable=False)
    work_type: Mapped[str] = mapped_column(String(24), nullable=False, default="repair")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    repair_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    restock_on_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    rma: Mapped["ReturnAuthorization"] = relationship(back_populates="repairs")


class DisposalRecord(Base, TimestampMixin, TenantMixin):
    """Disposition and environmental disposal record for unrecoverable returned goods."""

    __tablename__ = "disposal_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "disposal_number", name="uq_disposal_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    rma_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("return_authorizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    return_item_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("return_items.id", ondelete="SET NULL"), nullable=True
    )
    approved_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    disposal_number: Mapped[str] = mapped_column(String(50), nullable=False)
    disposal_method: Mapped[str] = mapped_column(String(32), nullable=False, default="recycle")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    disposal_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    salvage_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    disposed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    rma: Mapped["ReturnAuthorization"] = relationship(back_populates="disposals")
