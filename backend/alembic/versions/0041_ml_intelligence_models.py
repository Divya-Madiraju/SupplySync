"""Add demand_forecast_results table for PR #66."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0041_ml_intelligence_models"
down_revision = "0040_bi_analytics_snapshots"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "demand_forecast_results",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("product_id", sa.String(length=36), nullable=True),
        sa.Column("warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("region", sa.String(length=80), nullable=True),
        sa.Column("granularity", sa.String(length=20), nullable=False),
        sa.Column("horizon_periods", sa.Integer(), nullable=False),
        sa.Column("algorithm", sa.String(length=64), nullable=False),
        sa.Column("uses_synthetic_baseline", sa.Boolean(), nullable=False),
        sa.Column("training_sample_count", sa.Integer(), nullable=False),
        sa.Column("mae", sa.Float(), nullable=False),
        sa.Column("rmse", sa.Float(), nullable=False),
        sa.Column("mape_pct", sa.Float(), nullable=False),
        sa.Column("trend_direction", sa.String(length=20), nullable=False),
        sa.Column("seasonality_strength", sa.Float(), nullable=False),
        sa.Column("forecast_points_json", sa.Text(), nullable=False),
        sa.Column("feature_notes_json", sa.Text(), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_demand_forecasts_org", "demand_forecast_results", ["organization_id"])
    op.create_index("ix_demand_forecasts_product", "demand_forecast_results", ["product_id"])


def downgrade() -> None:
    op.drop_index("ix_demand_forecasts_product", table_name="demand_forecast_results")
    op.drop_index("ix_demand_forecasts_org", table_name="demand_forecast_results")
    op.drop_table("demand_forecast_results")
