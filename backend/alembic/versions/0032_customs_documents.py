"""Add customs_declarations and trade_documents tables for PR #50."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0032_customs_documents"
down_revision = "0031_import_export_trade"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customs_declarations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("trade_shipment_id", sa.String(length=36), nullable=False),
        sa.Column("declaration_number", sa.String(length=60), nullable=False),
        sa.Column("filing_type", sa.String(length=32), nullable=False),
        sa.Column("customs_authority", sa.String(length=120), nullable=False),
        sa.Column("duty_assessed", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("tax_assessed", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("is_external_integration", sa.Boolean(), nullable=False),
        sa.Column("filed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trade_shipment_id"], ["trade_shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "declaration_number", name="uq_customs_decl_org_num"),
    )
    op.create_index("ix_customs_declarations_trade", "customs_declarations", ["trade_shipment_id"])

    op.create_table(
        "trade_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("trade_shipment_id", sa.String(length=36), nullable=False),
        sa.Column("document_type", sa.String(length=40), nullable=False),
        sa.Column("document_number", sa.String(length=64), nullable=False),
        sa.Column("issuer_name", sa.String(length=160), nullable=True),
        sa.Column("issue_date", sa.Date(), nullable=True),
        sa.Column("file_uri", sa.String(length=500), nullable=True),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trade_shipment_id"], ["trade_shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trade_documents_trade", "trade_documents", ["trade_shipment_id"])


def downgrade() -> None:
    op.drop_index("ix_trade_documents_trade", table_name="trade_documents")
    op.drop_table("trade_documents")
    op.drop_index("ix_customs_declarations_trade", table_name="customs_declarations")
    op.drop_table("customs_declarations")
