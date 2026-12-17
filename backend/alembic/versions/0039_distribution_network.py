"""Add distribution_zones, distribution_center_profiles, network_transfer_plans for PR #59."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0039_distribution_network"
down_revision = "0038_cold_chain_monitoring"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "distribution_zones",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("zone_code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("region", sa.String(length=80), nullable=False),
        sa.Column("countries_csv", sa.String(length=255), nullable=False),
        sa.Column("target_sla_hours", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "zone_code", name="uq_dist_zone_org_code"),
    )
    op.create_index("ix_dist_zones_org", "distribution_zones", ["organization_id"])

    op.create_table(
        "distribution_center_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("warehouse_id", sa.String(length=36), nullable=False),
        sa.Column("zone_id", sa.String(length=36), nullable=True),
        sa.Column("dc_tier", sa.String(length=32), nullable=False),
        sa.Column("daily_throughput_capacity", sa.Integer(), nullable=False),
        sa.Column("operating_cost_per_unit", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["zone_id"], ["distribution_zones.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "warehouse_id", name="uq_dc_profile_org_wh"),
    )
    op.create_index("ix_dc_profiles_org", "distribution_center_profiles", ["organization_id"])

    op.create_table(
        "network_transfer_plans",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("plan_number", sa.String(length=50), nullable=False),
        sa.Column("source_dc_id", sa.String(length=36), nullable=False),
        sa.Column("destination_dc_id", sa.String(length=36), nullable=False),
        sa.Column("product_id", sa.String(length=36), nullable=True),
        sa.Column("route_id", sa.String(length=36), nullable=True),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("estimated_cost", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_dc_id"], ["distribution_center_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["destination_dc_id"], ["distribution_center_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "plan_number", name="uq_net_transfer_org_num"),
    )
    op.create_index("ix_net_transfers_org", "network_transfer_plans", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_net_transfers_org", table_name="network_transfer_plans")
    op.drop_table("network_transfer_plans")
    op.drop_index("ix_dc_profiles_org", table_name="distribution_center_profiles")
    op.drop_table("distribution_center_profiles")
    op.drop_index("ix_dist_zones_org", table_name="distribution_zones")
    op.drop_table("distribution_zones")
