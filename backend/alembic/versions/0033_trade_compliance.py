"""Add trade_compliance_checks table for PR #51."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0033_trade_compliance"
down_revision = "0032_customs_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trade_compliance_checks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("trade_shipment_id", sa.String(length=36), nullable=False),
        sa.Column("checked_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("screening_type", sa.String(length=40), nullable=False),
        sa.Column("jurisdiction", sa.String(length=40), nullable=False),
        sa.Column("result", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trade_shipment_id"], ["trade_shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["checked_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trade_compliance_trade", "trade_compliance_checks", ["trade_shipment_id"])


def downgrade() -> None:
    op.drop_index("ix_trade_compliance_trade", table_name="trade_compliance_checks")
    op.drop_table("trade_compliance_checks")
