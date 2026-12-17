"""Add disposal_records table for PR #47."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0030_disposal_return_costs"
down_revision = "0029_repair_refurbishment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "disposal_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("rma_id", sa.String(length=36), nullable=False),
        sa.Column("return_item_id", sa.String(length=36), nullable=True),
        sa.Column("approved_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("disposal_number", sa.String(length=50), nullable=False),
        sa.Column("disposal_method", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("disposal_cost", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("salvage_value", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("disposed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rma_id"], ["return_authorizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["return_item_id"], ["return_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "disposal_number", name="uq_disposal_org_num"),
    )
    op.create_index("ix_disposal_records_org", "disposal_records", ["organization_id"])
    op.create_index("ix_disposal_records_rma", "disposal_records", ["rma_id"])


def downgrade() -> None:
    op.drop_index("ix_disposal_records_rma", table_name="disposal_records")
    op.drop_index("ix_disposal_records_org", table_name="disposal_records")
    op.drop_table("disposal_records")
