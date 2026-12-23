"""ORM models for Warehouse Labor, Shift Scheduling & Operational Productivity."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class WarehouseWorker(Base, TimestampMixin, TenantMixin):
    """Registered warehouse associate bound to a primary warehouse facility."""

    __tablename__ = "warehouse_workers"
    __table_args__ = (
        UniqueConstraint("organization_id", "worker_code", name="uq_wh_worker_org_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    worker_code: Mapped[str] = mapped_column(String(40), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role_specialty: Mapped[str] = mapped_column(String(32), nullable=False, default="picker")
    hourly_capacity_units: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class WarehouseShift(Base, TimestampMixin, TenantMixin):
    """Scheduled warehouse operational shift with SLA targets and headcount plan."""

    __tablename__ = "warehouse_shifts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shift_name: Mapped[str] = mapped_column(String(100), nullable=False)
    shift_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    end_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=16)
    planned_headcount: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    sla_target_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="scheduled", index=True)


class WorkerShiftAssignment(Base, TimestampMixin, TenantMixin):
    """Assignment linking a worker and optional WarehouseTask onto a warehouse shift."""

    __tablename__ = "worker_shift_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shift_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouse_shifts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    worker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouse_workers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_task_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouse_tasks.id", ondelete="SET NULL"), nullable=True
    )
    task_type: Mapped[str] = mapped_column(String(32), nullable=False, default="picking")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="assigned", index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class WorkerProductivityRecord(Base, TimestampMixin, TenantMixin):
    """Immutable operational throughput & SLA tracking record for completed warehouse tasks."""

    __tablename__ = "worker_productivity_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    warehouse_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    worker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("warehouse_workers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shift_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouse_shifts.id", ondelete="SET NULL"), nullable=True
    )
    warehouse_task_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouse_tasks.id", ondelete="SET NULL"), nullable=True
    )
    task_type: Mapped[str] = mapped_column(String(32), nullable=False)
    units_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accurate_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sla_target_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    met_sla: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
