"""Shipment management ORM models: shipments, items, and documents."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class Shipment(Base, TimestampMixin, TenantMixin):
    """End-to-end freight shipment across suppliers, warehouses, and customer destinations."""

    __tablename__ = "shipments"
    __table_args__ = (
        UniqueConstraint("organization_id", "shipment_number", name="uq_shipments_org_num"),
        Index("ix_shipments_org_status", "organization_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    shipment_number: Mapped[str] = mapped_column(String(50), nullable=False)
    purchase_order_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    goods_receipt_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("goods_receipts.id", ondelete="SET NULL"), nullable=True
    )
    source_warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    destination_warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    origin_name: Mapped[str] = mapped_column(String(160), nullable=False)
    origin_city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    origin_country: Mapped[str] = mapped_column(String(80), nullable=False, default="United States")
    origin_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    origin_lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    destination_name: Mapped[str] = mapped_column(String(160), nullable=False)
    destination_city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    destination_country: Mapped[str] = mapped_column(String(80), nullable=False, default="United States")
    destination_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    destination_lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    carrier_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="normal")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    scheduled_dispatch_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_dispatch_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expected_delivery_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_delivery_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_delivery_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_weight_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False, default=Decimal("0.000"))
    total_volume_cbm: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False, default=Decimal("0.0000"))
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    items: Mapped[list["ShipmentItem"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan"
    )
    documents: Mapped[list["ShipmentDocument"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan"
    )
    tracking_events: Mapped[list["ShipmentTrackingEvent"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan", order_by="ShipmentTrackingEvent.event_timestamp"
    )
    milestones: Mapped[list["ShipmentMilestone"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan", order_by="ShipmentMilestone.sequence_order"
    )
    exceptions: Mapped[list["ShipmentException"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan"
    )


class ShipmentItem(Base, TimestampMixin, TenantMixin):
    """Line item allocated to a shipment."""

    __tablename__ = "shipment_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    po_item_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_order_items.id", ondelete="SET NULL"), nullable=True
    )
    sku_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity_shipped: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_weight_kg: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 3), nullable=True)
    lot_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    shipment: Mapped["Shipment"] = relationship(back_populates="items")


class ShipmentDocument(Base, TimestampMixin, TenantMixin):
    """Shipping paperwork (Bill of Lading, packing list, customs invoice, AWB)."""

    __tablename__ = "shipment_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(32), nullable=False, default="bol")
    document_number: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    file_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    uploaded_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    shipment: Mapped["Shipment"] = relationship(back_populates="documents")


class ShipmentTrackingEvent(Base, TenantMixin):
    """Chronological shipment tracking event (manual scan or clearly flagged simulated GPS)."""

    __tablename__ = "shipment_tracking_events"
    __table_args__ = (
        Index("ix_tracking_shipment_ts", "shipment_id", "event_timestamp"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    status_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    location_name: Mapped[str] = mapped_column(String(160), nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    delay_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    shipment: Mapped["Shipment"] = relationship(back_populates="tracking_events")


class ShipmentMilestone(Base, TimestampMixin, TenantMixin):
    """Planned vs. actual operational milestone for a shipment."""

    __tablename__ = "shipment_milestones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    milestone_name: Mapped[str] = mapped_column(String(120), nullable=False)
    milestone_type: Mapped[str] = mapped_column(String(32), nullable=False, default="checkpoint")
    location_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    planned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    shipment: Mapped["Shipment"] = relationship(back_populates="milestones")


class ShipmentException(Base, TimestampMixin, TenantMixin):
    """Operational exception or disruption reported against a shipment."""

    __tablename__ = "shipment_exceptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exception_type: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reported_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    shipment: Mapped["Shipment"] = relationship(back_populates="exceptions")
