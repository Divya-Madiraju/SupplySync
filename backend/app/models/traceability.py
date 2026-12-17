"""Product Traceability & Batch Origin ORM models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class BatchOriginRecord(Base, TimestampMixin, TenantMixin):
    """End-to-end batch and lot origin lineage connecting supplier, PO, inventory, and shipments."""

    __tablename__ = "batch_origin_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "batch_number", name="uq_batch_origin_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    batch_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    lot_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    purchase_order_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True
    )
    warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    inventory_item_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("inventory_items.id", ondelete="SET NULL"), nullable=True
    )
    origin_country: Mapped[str] = mapped_column(String(2), nullable=False, default="US")
    origin_facility: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    manufactured_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    quantity_produced: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    events: Mapped[list["TraceabilityEvent"]] = relationship(
        back_populates="batch",
        cascade="all, delete-orphan",
        order_by="TraceabilityEvent.occurred_at",
    )


class TraceabilityEvent(Base, TenantMixin):
    """Chain-of-custody event from supplier origin through warehouse storage and shipment delivery."""

    __tablename__ = "traceability_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    batch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("batch_origin_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    location_name: Mapped[str] = mapped_column(String(160), nullable=False)
    warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True
    )
    actor_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    batch: Mapped["BatchOriginRecord"] = relationship(back_populates="events")


class ProductRecall(Base, TimestampMixin, TenantMixin):
    """Product safety or quality recall tracking affected lots, notifications, and resolution."""

    __tablename__ = "product_recalls"
    __table_args__ = (
        UniqueConstraint("organization_id", "recall_number", name="uq_product_recall_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    recall_number: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="class_ii")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="initiated")
    initiated_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    initiated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    affected_batches: Mapped[list["RecallBatchImpact"]] = relationship(
        back_populates="recall", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["RecallNotification"]] = relationship(
        back_populates="recall", cascade="all, delete-orphan"
    )


class RecallBatchImpact(Base, TenantMixin):
    """Mapping between a ProductRecall and each affected BatchOriginRecord."""

    __tablename__ = "recall_batch_impacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    recall_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("product_recalls.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("batch_origin_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    affected_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    quarantined: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    disposition_status: Mapped[str] = mapped_column(String(24), nullable=False, default="quarantined")

    recall: Mapped["ProductRecall"] = relationship(back_populates="affected_batches")


class RecallNotification(Base, TenantMixin):
    """Outbound notification sent to warehouses, suppliers, or customers for a recall."""

    __tablename__ = "recall_notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    recall_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("product_recalls.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recipient_type: Mapped[str] = mapped_column(String(24), nullable=False, default="warehouse")
    recipient_name: Mapped[str] = mapped_column(String(160), nullable=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False, default="in_app")
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    recall: Mapped["ProductRecall"] = relationship(back_populates="notifications")
