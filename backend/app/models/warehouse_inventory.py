"""Warehouse Management (WMS) and Inventory Control ORM models."""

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

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class Warehouse(Base, TimestampMixin, TenantMixin):
    """Physical warehouse or distribution center."""

    __tablename__ = "warehouses"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_warehouses_org_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False, default="North America")
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="United States")
    city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    total_capacity_units: Mapped[int] = mapped_column(Integer, nullable=False, default=10000)
    occupied_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    supports_cold_chain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    bins: Mapped[list["StorageBin"]] = relationship(back_populates="warehouse", cascade="all, delete-orphan")
    tasks: Mapped[list["WarehouseTask"]] = relationship(back_populates="warehouse", cascade="all, delete-orphan")


class StorageBin(Base, TimestampMixin, TenantMixin):
    """Individual storage bin/rack location inside a warehouse."""

    __tablename__ = "storage_bins"
    __table_args__ = (
        UniqueConstraint("warehouse_id", "bin_code", name="uq_bins_wh_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bin_code: Mapped[str] = mapped_column(String(40), nullable=False)
    zone: Mapped[str] = mapped_column(String(40), nullable=False, default="A")
    aisle: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    rack: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    bin_type: Mapped[str] = mapped_column(String(32), nullable=False, default="standard")
    capacity_units: Mapped[int] = mapped_column(Integer, nullable=False, default=500)
    occupied_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    warehouse: Mapped["Warehouse"] = relationship(back_populates="bins")


class InventoryItem(Base, TimestampMixin, TenantMixin):
    """Stock balance record per warehouse, optional bin, product, and batch/lot."""

    __tablename__ = "inventory_items"
    __table_args__ = (
        Index("ix_inv_org_wh_prod", "organization_id", "warehouse_id", "product_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bin_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("storage_bins.id", ondelete="SET NULL"), nullable=True
    )
    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lot_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    quantity_on_hand: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity_reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reorder_point: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    max_stock_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))


class StockMovement(Base, TenantMixin):
    """Immutable inventory movement ledger entry."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        Index("ix_movements_org_created", "organization_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inventory_item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("inventory_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    movement_type: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    reference_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    performed_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class InventoryTransfer(Base, TimestampMixin, TenantMixin):
    """Inter-warehouse stock transfer workflow."""

    __tablename__ = "inventory_transfers"
    __table_args__ = (
        UniqueConstraint("organization_id", "transfer_number", name="uq_inv_transfer_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    transfer_number: Mapped[str] = mapped_column(String(50), nullable=False)
    source_warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    destination_warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_transit")
    requested_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class WarehouseTask(Base, TimestampMixin, TenantMixin):
    """Operational WMS task (putaway, picking, packing, dispatch, cycle count)."""

    __tablename__ = "warehouse_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reference_code: Mapped[str] = mapped_column(String(64), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="normal")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    assigned_to_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    warehouse: Mapped["Warehouse"] = relationship(back_populates="tasks")
