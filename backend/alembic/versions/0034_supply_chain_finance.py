"""Add vendor_payments and payment_schedules tables for PR #52."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0034_supply_chain_finance"
down_revision = "0033_trade_compliance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "vendor_payments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("payment_number", sa.String(length=50), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=True),
        sa.Column("purchase_invoice_id", sa.String(length=36), nullable=True),
        sa.Column("freight_invoice_id", sa.String(length=36), nullable=True),
        sa.Column("approved_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("amount", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("payment_method", sa.String(length=24), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("reference_code", sa.String(length=80), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_invoice_id"], ["purchase_invoices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["freight_invoice_id"], ["freight_invoices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "payment_number", name="uq_vendor_payment_org_num"),
    )
    op.create_index("ix_vendor_payments_org", "vendor_payments", ["organization_id"])
    op.create_index("ix_vendor_payments_pinv", "vendor_payments", ["purchase_invoice_id"])
    op.create_index("ix_vendor_payments_finv", "vendor_payments", ["freight_invoice_id"])

    op.create_table(
        "payment_schedules",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("schedule_name", sa.String(length=120), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=True),
        sa.Column("purchase_invoice_id", sa.String(length=36), nullable=True),
        sa.Column("freight_invoice_id", sa.String(length=36), nullable=True),
        sa.Column("total_amount", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("installment_count", sa.Integer(), nullable=False),
        sa.Column("frequency", sa.String(length=24), nullable=False),
        sa.Column("next_due_date", sa.Date(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_invoice_id"], ["purchase_invoices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["freight_invoice_id"], ["freight_invoices.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_payment_schedules_org", "payment_schedules", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_payment_schedules_org", table_name="payment_schedules")
    op.drop_table("payment_schedules")
    op.drop_index("ix_vendor_payments_finv", table_name="vendor_payments")
    op.drop_index("ix_vendor_payments_pinv", table_name="vendor_payments")
    op.drop_index("ix_vendor_payments_org", table_name="vendor_payments")
    op.drop_table("vendor_payments")
