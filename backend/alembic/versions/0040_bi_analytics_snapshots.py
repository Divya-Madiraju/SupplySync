"""Add custom_dashboard_configs and kpi_snapshots tables for PR #61."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0040_bi_analytics_snapshots"
down_revision = "0039_distribution_network"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "custom_dashboard_configs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("layout_json", sa.Text(), nullable=False),
        sa.Column("filters_json", sa.Text(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_custom_dashboards_org", "custom_dashboard_configs", ["organization_id"])

    op.create_table(
        "kpi_snapshots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("snapshot_name", sa.String(length=120), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("metrics_json", sa.Text(), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_kpi_snapshots_org", "kpi_snapshots", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_kpi_snapshots_org", table_name="kpi_snapshots")
    op.drop_table("kpi_snapshots")
    op.drop_index("ix_custom_dashboards_org", table_name="custom_dashboard_configs")
    op.drop_table("custom_dashboard_configs")
