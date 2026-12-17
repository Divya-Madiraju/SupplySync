"""Route planning and multi-stop delivery sequence tables.

Revision ID: 0013_routes
Revises: 0012_fleet_assignments
Create Date: 2026-12-17 06:55:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013_routes"
down_revision: Union[str, None] = "0012_fleet_assignments"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "routes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("route_code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("vehicle_id", sa.String(length=36), nullable=True),
        sa.Column("origin_name", sa.String(length=160), nullable=False),
        sa.Column("origin_lat", sa.Float(), nullable=False),
        sa.Column("origin_lng", sa.Float(), nullable=False),
        sa.Column("destination_name", sa.String(length=160), nullable=False),
        sa.Column("destination_lat", sa.Float(), nullable=False),
        sa.Column("destination_lng", sa.Float(), nullable=False),
        sa.Column("total_distance_km", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("estimated_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("estimated_cost", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("is_optimized", sa.Boolean(), nullable=False),
        sa.Column("is_estimated_only", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "route_code", name="uq_routes_org_code"),
    )
    op.create_index("ix_routes_organization_id", "routes", ["organization_id"], unique=False)

    op.create_table(
        "route_stops",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("route_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_order", sa.Integer(), nullable=False),
        sa.Column("location_name", sa.String(length=160), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("stop_type", sa.String(length=24), nullable=False),
        sa.Column("demand_weight_kg", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("service_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("estimated_arrival_offset_min", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_route_stops_organization_id", "route_stops", ["organization_id"], unique=False)
    op.create_index("ix_route_stops_route_id", "route_stops", ["route_id"], unique=False)


def downgrade() -> None:
    op.drop_table("route_stops")
    op.drop_table("routes")
