"""Add background_job_records table for Redis queue & DLQ tracking (PR #86)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0050_background_jobs_dlq"
down_revision = "0049_approval_workflows"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "background_job_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_retries", sa.Integer(), nullable=False),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("worker_id", sa.String(length=80), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("requested_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("dlq_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_jobs_org_idempotency"),
    )
    op.create_index("ix_jobs_org", "background_job_records", ["organization_id"])
    op.create_index("ix_jobs_status", "background_job_records", ["status"])
    op.create_index("ix_jobs_type", "background_job_records", ["job_type"])


def downgrade() -> None:
    op.drop_index("ix_jobs_type", table_name="background_job_records")
    op.drop_index("ix_jobs_status", table_name="background_job_records")
    op.drop_index("ix_jobs_org", table_name="background_job_records")
    op.drop_table("background_job_records")
