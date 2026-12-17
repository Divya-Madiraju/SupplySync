"""Delivery exceptions table.

Revision ID: 0016_delivery_exceptions
Revises: 0015_proof_of_delivery
Create Date: 2026-12-17 07:25:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0016_delivery_exceptions"
down_revision: Union[str, None] = "0015_proof_of_delivery"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "delivery_exceptions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("delivery_id", sa.String(length=36), nullable=False),
        sa.Column("exception_type", sa.String(length=40), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("auto_rescheduled", sa.Boolean(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reported_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["delivery_id"], ["deliveries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reported_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_delivery_exceptions_delivery_id", "delivery_exceptions", ["delivery_id"], unique=False)
    op.create_index("ix_delivery_exceptions_organization_id", "delivery_exceptions", ["organization_id"], unique=False)


def downgrade() -> None:
    op.drop_table("delivery_exceptions")
