"""Add sustainability_reports table for PR #72."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0045_ml_sustainability"
down_revision = "0044_ml_anomaly_alerts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sustainability_reports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("report_name", sa.String(length=140), nullable=False),
        sa.Column("transport_co2e_kg", sa.Float(), nullable=False),
        sa.Column("warehouse_co2e_kg", sa.Float(), nullable=False),
        sa.Column("total_co2e_kg", sa.Float(), nullable=False),
        sa.Column("avg_fuel_efficiency_km_per_l", sa.Float(), nullable=False),
        sa.Column("methodology_disclosure", sa.Text(), nullable=False),
        sa.Column("details_json", sa.Text(), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sustainability_reports_org", "sustainability_reports", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_sustainability_reports_org", table_name="sustainability_reports")
    op.drop_table("sustainability_reports")
