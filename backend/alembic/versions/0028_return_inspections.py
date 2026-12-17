"""Add return_inspections table.

Revision ID: 0028_return_inspections
Revises: 0027_reverse_logistics
Create Date: 2026-12-17 18:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0028_return_inspections"
down_revision: Union[str, None] = "0027_reverse_logistics"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "return_inspections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("rma_id", sa.String(length=36), nullable=False),
        sa.Column("return_item_id", sa.String(length=36), nullable=True),
        sa.Column("inspector_user_id", sa.String(length=36), nullable=True),
        sa.Column("inspected_condition", sa.String(length=32), nullable=False),
        sa.Column("recommended_disposition", sa.String(length=32), nullable=False),
        sa.Column("restock_quantity", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("inspected_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["inspector_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["return_item_id"], ["return_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["rma_id"], ["return_authorizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_return_inspections_organization_id", "return_inspections", ["organization_id"], unique=False)
    op.create_index("ix_return_inspections_rma_id", "return_inspections", ["rma_id"], unique=False)


def downgrade() -> None:
    op.drop_table("return_inspections")
