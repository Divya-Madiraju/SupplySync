"""Add quality_inspections and inspection_checklist_items tables.

Revision ID: 0021_quality_inspections
Revises: 0020_contract_sla_monitoring
Create Date: 2026-12-17 15:40:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0021_quality_inspections"
down_revision: Union[str, None] = "0020_contract_sla_monitoring"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "quality_inspections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("inspection_number", sa.String(length=50), nullable=False),
        sa.Column("inspection_type", sa.String(length=32), nullable=False),
        sa.Column("goods_receipt_id", sa.String(length=36), nullable=True),
        sa.Column("purchase_order_id", sa.String(length=36), nullable=True),
        sa.Column("supplier_id", sa.String(length=36), nullable=True),
        sa.Column("warehouse_id", sa.String(length=36), nullable=True),
        sa.Column("product_id", sa.String(length=36), nullable=True),
        sa.Column("lot_number", sa.String(length=64), nullable=True),
        sa.Column("inspected_quantity", sa.Integer(), nullable=False),
        sa.Column("accepted_quantity", sa.Integer(), nullable=False),
        sa.Column("rejected_quantity", sa.Integer(), nullable=False),
        sa.Column("quality_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("disposition", sa.String(length=32), nullable=False),
        sa.Column("inspector_user_id", sa.String(length=36), nullable=True),
        sa.Column("inspected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["goods_receipt_id"], ["goods_receipts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["inspector_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "inspection_number", name="uq_qc_insp_org_num"),
    )
    op.create_index("ix_qc_insp_org_disp", "quality_inspections", ["organization_id", "disposition"], unique=False)
    op.create_index("ix_quality_inspections_organization_id", "quality_inspections", ["organization_id"], unique=False)
    op.create_index("ix_quality_inspections_supplier_id", "quality_inspections", ["supplier_id"], unique=False)
    op.create_index("ix_quality_inspections_product_id", "quality_inspections", ["product_id"], unique=False)

    op.create_table(
        "inspection_checklist_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("inspection_id", sa.String(length=36), nullable=False),
        sa.Column("criterion_name", sa.String(length=120), nullable=False),
        sa.Column("expected_spec", sa.String(length=160), nullable=True),
        sa.Column("observed_value", sa.String(length=160), nullable=True),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["inspection_id"], ["quality_inspections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inspection_checklist_items_inspection_id", "inspection_checklist_items", ["inspection_id"], unique=False)
    op.create_index("ix_inspection_checklist_items_organization_id", "inspection_checklist_items", ["organization_id"], unique=False)


def downgrade() -> None:
    op.drop_table("inspection_checklist_items")
    op.drop_table("quality_inspections")
