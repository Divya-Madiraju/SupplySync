"""Proof of Delivery (POD) table.

Revision ID: 0015_proof_of_delivery
Revises: 0014_deliveries
Create Date: 2026-12-17 07:15:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0015_proof_of_delivery"
down_revision: Union[str, None] = "0014_deliveries"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "proof_of_deliveries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("delivery_id", sa.String(length=36), nullable=False),
        sa.Column("signed_by_name", sa.String(length=140), nullable=False),
        sa.Column("signature_data", sa.Text(), nullable=True),
        sa.Column("photo_url", sa.String(length=500), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("is_simulated_gps", sa.Boolean(), nullable=False),
        sa.Column("condition_status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("recorded_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["delivery_id"], ["deliveries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("delivery_id", name="uq_pod_delivery_id"),
    )
    op.create_index("ix_proof_of_deliveries_delivery_id", "proof_of_deliveries", ["delivery_id"], unique=False)
    op.create_index("ix_proof_of_deliveries_organization_id", "proof_of_deliveries", ["organization_id"], unique=False)


def downgrade() -> None:
    op.drop_table("proof_of_deliveries")
