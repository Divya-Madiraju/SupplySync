"""Add product_recalls, recall_batch_impacts, recall_notifications tables for PR #57."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0037_product_recalls"
down_revision = "0036_traceability_recalls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_recalls",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("recall_number", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("product_id", sa.String(length=36), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("initiated_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("initiated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["initiated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "recall_number", name="uq_product_recall_org_num"),
    )
    op.create_index("ix_product_recalls_org", "product_recalls", ["organization_id"])
    op.create_index("ix_product_recalls_prod", "product_recalls", ["product_id"])

    op.create_table(
        "recall_batch_impacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("recall_id", sa.String(length=36), nullable=False),
        sa.Column("batch_id", sa.String(length=36), nullable=False),
        sa.Column("affected_quantity", sa.Integer(), nullable=False),
        sa.Column("quarantined", sa.Boolean(), nullable=False),
        sa.Column("disposition_status", sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recall_id"], ["product_recalls.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["batch_id"], ["batch_origin_records.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recall_impacts_recall", "recall_batch_impacts", ["recall_id"])

    op.create_table(
        "recall_notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("recall_id", sa.String(length=36), nullable=False),
        sa.Column("recipient_type", sa.String(length=24), nullable=False),
        sa.Column("recipient_name", sa.String(length=160), nullable=False),
        sa.Column("channel", sa.String(length=24), nullable=False),
        sa.Column("acknowledged", sa.Boolean(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recall_id"], ["product_recalls.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recall_notif_recall", "recall_notifications", ["recall_id"])


def downgrade() -> None:
    op.drop_index("ix_recall_notif_recall", table_name="recall_notifications")
    op.drop_table("recall_notifications")
    op.drop_index("ix_recall_impacts_recall", table_name="recall_batch_impacts")
    op.drop_table("recall_batch_impacts")
    op.drop_index("ix_product_recalls_prod", table_name="product_recalls")
    op.drop_index("ix_product_recalls_org", table_name="product_recalls")
    op.drop_table("product_recalls")
