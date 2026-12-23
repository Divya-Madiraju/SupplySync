"""Add customer_orders and customer_order_items tables for PR #96."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0052_customer_orders"
down_revision = "0051_scheduled_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customer_orders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("order_number", sa.String(length=50), nullable=False),
        sa.Column("customer_name", sa.String(length=160), nullable=False),
        sa.Column("customer_email", sa.String(length=255), nullable=True),
        sa.Column("destination_city", sa.String(length=80), nullable=True),
        sa.Column("destination_country", sa.String(length=80), nullable=False),
        sa.Column("warehouse_id", sa.String(length=36), nullable=False),
        sa.Column("linked_shipment_id", sa.String(length=36), nullable=True),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("requested_delivery_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("total_amount", sa.Numeric(16, 2), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["linked_shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "order_number", name="uq_cust_orders_org_num"),
    )
    op.create_index("ix_cust_orders_org", "customer_orders", ["organization_id"])
    op.create_index("ix_cust_orders_status", "customer_orders", ["status"])
    op.create_index("ix_cust_orders_wh", "customer_orders", ["warehouse_id"])

    op.create_table(
        "customer_order_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("customer_order_id", sa.String(length=36), nullable=False),
        sa.Column("product_id", sa.String(length=36), nullable=False),
        sa.Column("inventory_item_id", sa.String(length=36), nullable=True),
        sa.Column("sku_snapshot", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("quantity_ordered", sa.Integer(), nullable=False),
        sa.Column("quantity_allocated", sa.Integer(), nullable=False),
        sa.Column("quantity_fulfilled", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 4), nullable=False),
        sa.Column("line_total", sa.Numeric(16, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["customer_order_id"], ["customer_orders.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["inventory_item_id"], ["inventory_items.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cust_order_items_org", "customer_order_items", ["organization_id"])
    op.create_index("ix_cust_order_items_order", "customer_order_items", ["customer_order_id"])
    op.create_index("ix_cust_order_items_prod", "customer_order_items", ["product_id"])


def downgrade() -> None:
    op.drop_index("ix_cust_order_items_prod", table_name="customer_order_items")
    op.drop_index("ix_cust_order_items_order", table_name="customer_order_items")
    op.drop_index("ix_cust_order_items_org", table_name="customer_order_items")
    op.drop_table("customer_order_items")
    op.drop_index("ix_cust_orders_wh", table_name="customer_orders")
    op.drop_index("ix_cust_orders_status", table_name="customer_orders")
    op.drop_index("ix_cust_orders_org", table_name="customer_orders")
    op.drop_table("customer_orders")
