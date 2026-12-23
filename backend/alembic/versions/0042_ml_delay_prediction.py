"""Add delay_prediction_records table for PR #67."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0042_ml_delay_prediction"
down_revision = "0041_ml_intelligence_models"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "delay_prediction_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("carrier_name", sa.String(length=120), nullable=False),
        sa.Column("origin_name", sa.String(length=160), nullable=False),
        sa.Column("destination_name", sa.String(length=160), nullable=False),
        sa.Column("delay_probability", sa.Float(), nullable=False),
        sa.Column("predicted_delay_hours", sa.Float(), nullable=False),
        sa.Column("risk_tier", sa.String(length=20), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("estimated_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("model_accuracy", sa.Float(), nullable=False),
        sa.Column("model_f1", sa.Float(), nullable=False),
        sa.Column("model_roc_auc", sa.Float(), nullable=False),
        sa.Column("uses_synthetic_training", sa.Boolean(), nullable=False),
        sa.Column("contributing_factors_json", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_delay_predictions_org", "delay_prediction_records", ["organization_id"])
    op.create_index("ix_delay_predictions_shipment", "delay_prediction_records", ["shipment_id"])


def downgrade() -> None:
    op.drop_index("ix_delay_predictions_shipment", table_name="delay_prediction_records")
    op.drop_index("ix_delay_predictions_org", table_name="delay_prediction_records")
    op.drop_table("delay_prediction_records")
