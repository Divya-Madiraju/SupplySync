"""Fleet vehicles, vehicle types, maintenance, and fuel logs tables.

Revision ID: 0010_fleet_vehicles
Revises: 0009_transporters
Create Date: 2026-12-17 06:25:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_fleet_vehicles"
down_revision: Union[str, None] = "0009_transporters"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "vehicle_types",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("max_payload_kg", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("max_volume_cbm", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("fuel_type", sa.String(length=32), nullable=False),
        sa.Column("refrigerated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code", name="uq_vehicle_types_org_code"),
    )
    op.create_index("ix_vehicle_types_organization_id", "vehicle_types", ["organization_id"], unique=False)

    op.create_table(
        "vehicles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("vehicle_type_id", sa.String(length=36), nullable=True),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("home_warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("registration_number", sa.String(length=40), nullable=False),
        sa.Column("vin", sa.String(length=64), nullable=True),
        sa.Column("make", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("capacity_weight_kg", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("capacity_volume_cbm", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("odometer_km", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["home_warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vehicle_type_id"], ["vehicle_types.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "registration_number", name="uq_vehicles_org_reg"),
    )
    op.create_index("ix_vehicles_organization_id", "vehicles", ["organization_id"], unique=False)
    op.create_index("ix_vehicles_status", "vehicles", ["status"], unique=False)

    op.create_table(
        "vehicle_maintenance_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("vehicle_id", sa.String(length=36), nullable=False),
        sa.Column("maintenance_type", sa.String(length=32), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("next_service_date", sa.Date(), nullable=True),
        sa.Column("odometer_km", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("vendor_name", sa.String(length=140), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vehicle_maintenance_records_organization_id", "vehicle_maintenance_records", ["organization_id"], unique=False)
    op.create_index("ix_vehicle_maintenance_records_vehicle_id", "vehicle_maintenance_records", ["vehicle_id"], unique=False)

    op.create_table(
        "fuel_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("vehicle_id", sa.String(length=36), nullable=False),
        sa.Column("fuel_date", sa.Date(), nullable=False),
        sa.Column("liters", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("total_cost", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("odometer_km", sa.Integer(), nullable=False),
        sa.Column("station_name", sa.String(length=120), nullable=True),
        sa.Column("efficiency_km_per_liter", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fuel_records_organization_id", "fuel_records", ["organization_id"], unique=False)
    op.create_index("ix_fuel_records_vehicle_id", "fuel_records", ["vehicle_id"], unique=False)


def downgrade() -> None:
    op.drop_table("fuel_records")
    op.drop_table("vehicle_maintenance_records")
    op.drop_table("vehicles")
    op.drop_table("vehicle_types")
