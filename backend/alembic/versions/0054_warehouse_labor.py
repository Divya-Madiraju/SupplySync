"""Add warehouse labor, shifts, assignments and productivity tables (PR #99)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0054_warehouse_labor"
down_revision = "0053_sop_scenarios"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "warehouse_workers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("warehouse_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("worker_code", sa.String(length=40), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("role_specialty", sa.String(length=32), nullable=False),
        sa.Column("hourly_capacity_units", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "worker_code", name="uq_wh_worker_org_code"),
    )
    op.create_index("ix_wh_workers_org", "warehouse_workers", ["organization_id"])
    op.create_index("ix_wh_workers_wh", "warehouse_workers", ["warehouse_id"])

    op.create_table(
        "warehouse_shifts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("warehouse_id", sa.String(length=36), nullable=False),
        sa.Column("shift_name", sa.String(length=100), nullable=False),
        sa.Column("shift_date", sa.Date(), nullable=False),
        sa.Column("start_hour", sa.Integer(), nullable=False),
        sa.Column("end_hour", sa.Integer(), nullable=False),
        sa.Column("planned_headcount", sa.Integer(), nullable=False),
        sa.Column("sla_target_minutes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_wh_shifts_org", "warehouse_shifts", ["organization_id"])
    op.create_index("ix_wh_shifts_wh", "warehouse_shifts", ["warehouse_id"])
    op.create_index("ix_wh_shifts_date", "warehouse_shifts", ["shift_date"])

    op.create_table(
        "worker_shift_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("warehouse_id", sa.String(length=36), nullable=False),
        sa.Column("shift_id", sa.String(length=36), nullable=False),
        sa.Column("worker_id", sa.String(length=36), nullable=False),
        sa.Column("warehouse_task_id", sa.String(length=36), nullable=True),
        sa.Column("task_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shift_id"], ["warehouse_shifts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["worker_id"], ["warehouse_workers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_task_id"], ["warehouse_tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_wh_assign_org", "worker_shift_assignments", ["organization_id"])
    op.create_index("ix_wh_assign_shift", "worker_shift_assignments", ["shift_id"])
    op.create_index("ix_wh_assign_worker", "worker_shift_assignments", ["worker_id"])

    op.create_table(
        "worker_productivity_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("warehouse_id", sa.String(length=36), nullable=False),
        sa.Column("worker_id", sa.String(length=36), nullable=False),
        sa.Column("shift_id", sa.String(length=36), nullable=True),
        sa.Column("warehouse_task_id", sa.String(length=36), nullable=True),
        sa.Column("task_type", sa.String(length=32), nullable=False),
        sa.Column("units_processed", sa.Integer(), nullable=False),
        sa.Column("accurate_units", sa.Integer(), nullable=False),
        sa.Column("error_units", sa.Integer(), nullable=False),
        sa.Column("completion_minutes", sa.Integer(), nullable=False),
        sa.Column("sla_target_minutes", sa.Integer(), nullable=False),
        sa.Column("met_sla", sa.Boolean(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["worker_id"], ["warehouse_workers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shift_id"], ["warehouse_shifts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["warehouse_task_id"], ["warehouse_tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_wh_prod_org", "worker_productivity_records", ["organization_id"])
    op.create_index("ix_wh_prod_wh", "worker_productivity_records", ["warehouse_id"])
    op.create_index("ix_wh_prod_worker", "worker_productivity_records", ["worker_id"])


def downgrade() -> None:
    op.drop_index("ix_wh_prod_worker", table_name="worker_productivity_records")
    op.drop_index("ix_wh_prod_wh", table_name="worker_productivity_records")
    op.drop_index("ix_wh_prod_org", table_name="worker_productivity_records")
    op.drop_table("worker_productivity_records")
    op.drop_index("ix_wh_assign_worker", table_name="worker_shift_assignments")
    op.drop_index("ix_wh_assign_shift", table_name="worker_shift_assignments")
    op.drop_index("ix_wh_assign_org", table_name="worker_shift_assignments")
    op.drop_table("worker_shift_assignments")
    op.drop_index("ix_wh_shifts_date", table_name="warehouse_shifts")
    op.drop_index("ix_wh_shifts_wh", table_name="warehouse_shifts")
    op.drop_index("ix_wh_shifts_org", table_name="warehouse_shifts")
    op.drop_table("warehouse_shifts")
    op.drop_index("ix_wh_workers_wh", table_name="warehouse_workers")
    op.drop_index("ix_wh_workers_org", table_name="warehouse_workers")
    op.drop_table("warehouse_workers")
