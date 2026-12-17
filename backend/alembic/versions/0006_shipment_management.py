"""Shipment management foundation tables: shipments, items, and documents.

Revision ID: 0006_shipment_management
Revises: 0005_warehouse_and_inventory
Create Date: 2026-12-17 05:45:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_shipment_management"
down_revision: Union[str, None] = "0005_warehouse_and_inventory"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "shipments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_number", sa.String(length=50), nullable=False),
        sa.Column("purchase_order_id", sa.String(length=36), nullable=True),
        sa.Column("goods_receipt_id", sa.String(length=36), nullable=True),
        sa.Column("source_warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("destination_warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("origin_name", sa.String(length=160), nullable=False),
        sa.Column("origin_city", sa.String(length=80), nullable=True),
        sa.Column("origin_country", sa.String(length=80), nullable=False),
        sa.Column("origin_lat", sa.Float(), nullable=True),
        sa.Column("origin_lng", sa.Float(), nullable=True),
        sa.Column("destination_name", sa.String(length=160), nullable=False),
        sa.Column("destination_city", sa.String(length=80), nullable=True),
        sa.Column("destination_country", sa.String(length=80), nullable=False),
        sa.Column("destination_lat", sa.Float(), nullable=True),
        sa.Column("destination_lng", sa.Float(), nullable=True),
        sa.Column("carrier_name", sa.String(length=120), nullable=True),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("scheduled_dispatch_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_dispatch_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expected_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_weight_kg", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("total_volume_cbm", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["destination_warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["goods_receipt_id"], ["goods_receipts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "shipment_number", name="uq_shipments_org_num"),
    )
    op.create_index("ix_shipments_org_status", "shipments", ["organization_id", "status"], unique=False)
    op.create_index("ix_shipments_organization_id", "shipments", ["organization_id"], unique=False)
    op.create_index("ix_shipments_purchase_order_id", "shipments", ["purchase_order_id"], unique=False)

    op.create_table(
        "shipment_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("product_id", sa.String(length=36), nullable=True),
        sa.Column("po_item_id", sa.String(length=36), nullable=True),
        sa.Column("sku_snapshot", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("quantity_shipped", sa.Integer(), nullable=False),
        sa.Column("unit_weight_kg", sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column("lot_number", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["po_item_id"], ["purchase_order_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_shipment_items_organization_id", "shipment_items", ["organization_id"], unique=False)
    op.create_index("ix_shipment_items_shipment_id", "shipment_items", ["shipment_id"], unique=False)

    op.create_table(
        "shipment_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=False),
        sa.Column("document_number", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("file_url", sa.String(length=500), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_shipment_documents_organization_id", "shipment_documents", ["organization_id"], unique=False)
    op.create_index("ix_shipment_documents_shipment_id", "shipment_documents", ["shipment_id"], unique=False)


def downgrade() -> None:
    op.drop_table("shipment_documents")
    op.drop_table("shipment_items")
    op.drop_table("shipments")
