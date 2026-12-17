"""Fleet management ORM models: vehicle types, vehicles, maintenance, and fuel logs."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class VehicleType(Base, TimestampMixin, TenantMixin):
    """Standardized vehicle specification and capacity class."""

    __tablename__ = "vehicle_types"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_vehicle_types_org_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    max_payload_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    max_volume_cbm: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    fuel_type: Mapped[str] = mapped_column(String(32), nullable=False, default="diesel")
    refrigerated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    vehicles: Mapped[list["Vehicle"]] = relationship(back_populates="vehicle_type")


class Vehicle(Base, TimestampMixin, TenantMixin):
    """Physical fleet vehicle master record."""

    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("organization_id", "registration_number", name="uq_vehicles_org_reg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_type_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("vehicle_types.id", ondelete="SET NULL"), nullable=True
    )
    transporter_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True
    )
    home_warehouse_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    registration_number: Mapped[str] = mapped_column(String(40), nullable=False)
    vin: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    make: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False, default=2025)
    capacity_weight_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    capacity_volume_cbm: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="available", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    vehicle_type: Mapped[Optional["VehicleType"]] = relationship(back_populates="vehicles")
    maintenance_records: Mapped[list["VehicleMaintenanceRecord"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    fuel_records: Mapped[list["FuelRecord"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )


class VehicleMaintenanceRecord(Base, TimestampMixin, TenantMixin):
    """Scheduled or completed maintenance record for a fleet vehicle."""

    __tablename__ = "vehicle_maintenance_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    maintenance_type: Mapped[str] = mapped_column(String(32), nullable=False, default="preventive")
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    next_service_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    vendor_name: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="scheduled")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="maintenance_records")


class FuelRecord(Base, TimestampMixin, TenantMixin):
    """Fuel consumption and operating cost record."""

    __tablename__ = "fuel_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fuel_date: Mapped[date] = mapped_column(Date, nullable=False)
    liters: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False)
    station_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    efficiency_km_per_liter: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="fuel_records")


class Driver(Base, TimestampMixin, TenantMixin):
    """Commercial driver profile with RBAC-protected license and contact PII."""

    __tablename__ = "drivers"
    __table_args__ = (
        UniqueConstraint("organization_id", "employee_code", name="uq_drivers_org_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    transporter_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True
    )
    employee_code: Mapped[str] = mapped_column(String(40), nullable=False)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    license_number: Mapped[str] = mapped_column(String(64), nullable=False)
    license_class: Mapped[str] = mapped_column(String(24), nullable=False, default="CDL-A")
    license_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    availability_status: Mapped[str] = mapped_column(String(24), nullable=False, default="available", index=True)
    safety_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("100.00"))
    on_time_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("100.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    documents: Mapped[list["DriverDocument"]] = relationship(
        back_populates="driver", cascade="all, delete-orphan"
    )


class DriverDocument(Base, TimestampMixin, TenantMixin):
    """Driver compliance credential or certification document."""

    __tablename__ = "driver_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    driver_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(40), nullable=False)
    document_number: Mapped[str] = mapped_column(String(64), nullable=False)
    issued_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="verified")

    driver: Mapped["Driver"] = relationship(back_populates="documents")


class FleetAssignment(Base, TimestampMixin, TenantMixin):
    """Operational allocation of a vehicle and driver to a shipment or dispatch."""

    __tablename__ = "fleet_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    driver_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expected_return_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    released_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active", index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
