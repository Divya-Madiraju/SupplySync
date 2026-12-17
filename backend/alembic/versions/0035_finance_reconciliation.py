"""Add invoice_reconciliations table for PR #54."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0035_finance_reconciliation"
down_revision = "0034_supply_chain_finance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "invoice_reconciliations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("reconciliation_type", sa.String(length=24), nullable=False),
        sa.Column("purchase_invoice_id", sa.String(length=36), nullable=True),
        sa.Column("purchase_order_id", sa.String(length=36), nullable=True),
        sa.Column("goods_receipt_id", sa.String(length=36), nullable=True),
        sa.Column("freight_invoice_id", sa.String(length=36), nullable=True),
        sa.Column("expected_amount", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("invoiced_amount", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("variance_amount", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("match_status", sa.String(length=24), nullable=False),
        sa.Column("reconciled_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("reconciled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["purchase_invoice_id"], ["purchase_invoices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["goods_receipt_id"], ["goods_receipts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["freight_invoice_id"], ["freight_invoices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reconciled_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inv_recon_org", "invoice_reconciliations", ["organization_id"])
    op.create_index("ix_inv_recon_pinv", "invoice_reconciliations", ["purchase_invoice_id"])
    op.create_index("ix_inv_recon_finv", "invoice_reconciliations", ["freight_invoice_id"])


def downgrade() -> None:
    op.drop_index("ix_inv_recon_finv", table_name="invoice_reconciliations")
    op.drop_index("ix_inv_recon_pinv", table_name="invoice_reconciliations")
    op.drop_index("ix_inv_recon_org", table_name="invoice_reconciliations")
    op.drop_table("invoice_reconciliations")
