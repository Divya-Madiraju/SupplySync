"""Add repair_refurbishment_orders table for PR #46."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0029_repair_refurbishment"
down_revision = "0028_return_inspections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "repair_refurbishment_orders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("rma_id", sa.String(length=36), nullable=False),
        sa.Column("return_item_id", sa.String(length=36), nullable=True),
        sa.Column("assigned_user_id", sa.String(length=36), nullable=True),
        sa.Column("order_number", sa.String(length=50), nullable=False),
        sa.Column("work_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("repair_cost", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("restock_on_complete", sa.Boolean(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rma_id"], ["return_authorizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["return_item_id"], ["return_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "order_number", name="uq_repair_order_org_num"),
    )
    op.create_index("ix_repair_refurbishment_orders_org", "repair_refurbishment_orders", ["organization_id"])
    op.create_index("ix_repair_refurbishment_orders_rma", "repair_refurbishment_orders", ["rma_id"])


def downgrade() -> None:
    op.drop_index("ix_repair_refurbishment_orders_rma", table_name="repair_refurbishment_orders")
    op.drop_index("ix_repair_refurbishment_orders_org", table_name="repair_refurbishment_orders")
    op.drop_table("repair_refurbishment_orders")
