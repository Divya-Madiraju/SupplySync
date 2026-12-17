"""Add trade_shipments and customs_milestones tables for PR #48."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0031_import_export_trade"
down_revision = "0030_disposal_return_costs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trade_shipments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("trade_number", sa.String(length=50), nullable=False),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("supplier_id", sa.String(length=36), nullable=True),
        sa.Column("purchase_order_id", sa.String(length=36), nullable=True),
        sa.Column("origin_country", sa.String(length=2), nullable=False),
        sa.Column("destination_country", sa.String(length=2), nullable=False),
        sa.Column("port_of_loading", sa.String(length=120), nullable=True),
        sa.Column("port_of_discharge", sa.String(length=120), nullable=True),
        sa.Column("incoterm", sa.String(length=16), nullable=False),
        sa.Column("hs_code", sa.String(length=32), nullable=True),
        sa.Column("declared_value", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("duty_rate_percent", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("estimated_duty_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("other_charges_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("customs_status", sa.String(length=24), nullable=False),
        sa.Column("broker_name", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_orders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "trade_number", name="uq_trade_shipment_org_num"),
    )
    op.create_index("ix_trade_shipments_org", "trade_shipments", ["organization_id"])
    op.create_index("ix_trade_shipments_shipment", "trade_shipments", ["shipment_id"])

    op.create_table(
        "customs_milestones",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("trade_shipment_id", sa.String(length=36), nullable=False),
        sa.Column("milestone_code", sa.String(length=48), nullable=False),
        sa.Column("location", sa.String(length=160), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trade_shipment_id"], ["trade_shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customs_milestones_trade", "customs_milestones", ["trade_shipment_id"])


def downgrade() -> None:
    op.drop_index("ix_customs_milestones_trade", table_name="customs_milestones")
    op.drop_table("customs_milestones")
    op.drop_index("ix_trade_shipments_shipment", table_name="trade_shipments")
    op.drop_index("ix_trade_shipments_org", table_name="trade_shipments")
    op.drop_table("trade_shipments")
