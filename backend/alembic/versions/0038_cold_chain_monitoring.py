"""Add cold_chain_profiles, temperature_readings, and alerts tables for PR #58."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0038_cold_chain_monitoring"
down_revision = "0037_product_recalls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cold_chain_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("product_id", sa.String(length=36), nullable=False),
        sa.Column("warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("min_temp_c", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("max_temp_c", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("target_humidity_pct", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("monitoring_interval_minutes", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cold_chain_profiles_prod", "cold_chain_profiles", ["product_id"])

    op.create_table(
        "temperature_readings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("profile_id", sa.String(length=36), nullable=True),
        sa.Column("warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("sensor_id", sa.String(length=64), nullable=False),
        sa.Column("temperature_c", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("humidity_pct", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("is_excursion", sa.Boolean(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["cold_chain_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_temp_readings_profile", "temperature_readings", ["profile_id"])
    op.create_index("ix_temp_readings_wh", "temperature_readings", ["warehouse_id"])

    op.create_table(
        "temperature_excursion_alerts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("reading_id", sa.String(length=36), nullable=False),
        sa.Column("profile_id", sa.String(length=36), nullable=True),
        sa.Column("warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("deviation_c", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("acknowledged_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reading_id"], ["temperature_readings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["cold_chain_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["acknowledged_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_temp_excursions_reading", "temperature_excursion_alerts", ["reading_id"])


def downgrade() -> None:
    op.drop_index("ix_temp_excursions_reading", table_name="temperature_excursion_alerts")
    op.drop_table("temperature_excursion_alerts")
    op.drop_index("ix_temp_readings_wh", table_name="temperature_readings")
    op.drop_index("ix_temp_readings_profile", table_name="temperature_readings")
    op.drop_table("temperature_readings")
    op.drop_index("ix_cold_chain_profiles_prod", table_name="cold_chain_profiles")
    op.drop_table("cold_chain_profiles")
