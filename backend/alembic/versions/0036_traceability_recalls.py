"""Add batch_origin_records and traceability_events tables for PR #56."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0036_traceability_recalls"
down_revision = "0035_finance_reconciliation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "batch_origin_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("batch_number", sa.String(length=64), nullable=False),
        sa.Column("lot_number", sa.String(length=64), nullable=True),
        sa.Column("product_id", sa.String(length=36), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=True),
        sa.Column("purchase_order_id", sa.String(length=36), nullable=True),
        sa.Column("warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("inventory_item_id", sa.String(length=36), nullable=True),
        sa.Column("origin_country", sa.String(length=2), nullable=False),
        sa.Column("origin_facility", sa.String(length=160), nullable=True),
        sa.Column("manufactured_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("quantity_produced", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["inventory_item_id"], ["inventory_items.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "batch_number", name="uq_batch_origin_org_num"),
    )
    op.create_index("ix_batch_origin_org", "batch_origin_records", ["organization_id"])
    op.create_index("ix_batch_origin_lot", "batch_origin_records", ["lot_number"])

    op.create_table(
        "traceability_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("batch_id", sa.String(length=36), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("location_name", sa.String(length=160), nullable=False),
        sa.Column("warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["batch_id"], ["batch_origin_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_traceability_events_batch", "traceability_events", ["batch_id"])


def downgrade() -> None:
    op.drop_index("ix_traceability_events_batch", table_name="traceability_events")
    op.drop_table("traceability_events")
    op.drop_index("ix_batch_origin_lot", table_name="batch_origin_records")
    op.drop_index("ix_batch_origin_org", table_name="batch_origin_records")
    op.drop_table("batch_origin_records")
