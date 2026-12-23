"""Add anomaly_detection_alerts table for PR #71."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0044_ml_anomaly_alerts"
down_revision = "0043_ml_risk_assessments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "anomaly_detection_alerts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("domain", sa.String(length=32), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column("anomaly_type", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("anomaly_score", sa.Float(), nullable=False),
        sa.Column("detection_method", sa.String(length=48), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("investigation_notes", sa.Text(), nullable=True),
        sa.Column("resolved_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_anomaly_alerts_org", "anomaly_detection_alerts", ["organization_id"])
    op.create_index("ix_anomaly_alerts_status", "anomaly_detection_alerts", ["status"])


def downgrade() -> None:
    op.drop_index("ix_anomaly_alerts_status", table_name="anomaly_detection_alerts")
    op.drop_index("ix_anomaly_alerts_org", table_name="anomaly_detection_alerts")
    op.drop_table("anomaly_detection_alerts")
