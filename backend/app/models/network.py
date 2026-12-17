"""Distribution Network Management ORM models linking warehouses, zones, and transfer plans."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid


class DistributionZone(Base, TimestampMixin, TenantMixin):
    """Geographic distribution territory with regional SLA targets."""

    __tablename__ = "distribution_zones"
    __table_args__ = (
        UniqueConstraint("organization_id", "zone_code", name="uq_dist_zone_org_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    zone_code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    countries_csv: Mapped[str] = mapped_column(String(255), nullable=False, default="US")
    target_sla_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=48)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class DistributionCenterProfile(Base, TimestampMixin, TenantMixin):
    """Distribution network node wrapping an existing Warehouse with tier and throughput SLA."""

    __tablename__ = "distribution_center_profiles"
    __table_args__ = (
        UniqueConstraint("organization_id", "warehouse_id", name="uq_dc_profile_org_wh"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("distribution_zones.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dc_tier: Mapped[str] = mapped_column(String(32), nullable=False, default="regional_dc")
    daily_throughput_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=2000)
    operating_cost_per_unit: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), nullable=False, default=Decimal("1.2500")
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")


class NetworkTransferPlan(Base, TimestampMixin, TenantMixin):
    """Inter-distribution-center replenishment plan backed by Shipments upon dispatch."""

    __tablename__ = "network_transfer_plans"
    __table_args__ = (
        UniqueConstraint("organization_id", "plan_number", name="uq_net_transfer_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    plan_number: Mapped[str] = mapped_column(String(50), nullable=False)
    source_dc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("distribution_center_profiles.id", ondelete="CASCADE"), nullable=False
    )
    destination_dc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("distribution_center_profiles.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    route_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="SET NULL"), nullable=True
    )
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="planned")
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
