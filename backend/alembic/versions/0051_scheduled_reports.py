"""Add scheduled_report_configs and scheduled_report_runs tables (PR #88)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0051_scheduled_reports"
down_revision = "0050_background_jobs_dlq"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scheduled_report_configs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("report_type", sa.String(length=48), nullable=False),
        sa.Column("cadence", sa.String(length=24), nullable=False),
        sa.Column("delivery_channels_json", sa.Text(), nullable=False),
        sa.Column("recipients_json", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sched_reports_org", "scheduled_report_configs", ["organization_id"])
    op.create_index("ix_sched_reports_type", "scheduled_report_configs", ["report_type"])

    op.create_table(
        "scheduled_report_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("report_config_id", sa.String(length=36), nullable=False),
        sa.Column("report_type", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("triggered_by", sa.String(length=24), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("summary_json", sa.Text(), nullable=False),
        sa.Column("csv_content", sa.Text(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["report_config_id"], ["scheduled_report_configs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_report_runs_org", "scheduled_report_runs", ["organization_id"])
    op.create_index("ix_report_runs_cfg", "scheduled_report_runs", ["report_config_id"])
    op.create_index("ix_report_runs_status", "scheduled_report_runs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_report_runs_status", table_name="scheduled_report_runs")
    op.drop_index("ix_report_runs_cfg", table_name="scheduled_report_runs")
    op.drop_index("ix_report_runs_org", table_name="scheduled_report_runs")
    op.drop_table("scheduled_report_runs")
    op.drop_index("ix_sched_reports_type", table_name="scheduled_report_configs")
    op.drop_index("ix_sched_reports_org", table_name="scheduled_report_configs")
    op.drop_table("scheduled_report_configs")
