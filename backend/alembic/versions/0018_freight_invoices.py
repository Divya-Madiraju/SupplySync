"""Freight invoices and payment tracking table.

Revision ID: 0018_freight_invoices
Revises: 0017_freight_costs
Create Date: 2026-12-17 07:45:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0018_freight_invoices"
down_revision: Union[str, None] = "0017_freight_costs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "freight_invoices",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("invoice_number", sa.String(length=64), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("invoice_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("estimated_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("billed_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("variance_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("audit_status", sa.String(length=24), nullable=False),
        sa.Column("payment_reference", sa.String(length=80), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "invoice_number", name="uq_freight_invoices_org_num"),
    )
    op.create_index("ix_freight_invoices_organization_id", "freight_invoices", ["organization_id"], unique=False)
    op.create_index("ix_freight_invoices_shipment_id", "freight_invoices", ["shipment_id"], unique=False)
    op.create_index("ix_freight_invoices_transporter_id", "freight_invoices", ["transporter_id"], unique=False)


def downgrade() -> None:
    op.drop_table("freight_invoices")
