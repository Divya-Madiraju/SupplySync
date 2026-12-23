"""Add risk_assessment_records table for PR #68."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0043_ml_risk_assessments"
down_revision = "0042_ml_delay_prediction"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "risk_assessment_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("scope", sa.String(length=24), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=True),
        sa.Column("overall_risk_score", sa.Float(), nullable=False),
        sa.Column("risk_tier", sa.String(length=20), nullable=False),
        sa.Column("dimensions_json", sa.Text(), nullable=False),
        sa.Column("mitigations_json", sa.Text(), nullable=False),
        sa.Column("vulnerability_summary", sa.Text(), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_risk_assessments_org", "risk_assessment_records", ["organization_id"])
    op.create_index("ix_risk_assessments_supplier", "risk_assessment_records", ["supplier_id"])


def downgrade() -> None:
    op.drop_index("ix_risk_assessments_supplier", table_name="risk_assessment_records")
    op.drop_index("ix_risk_assessments_org", table_name="risk_assessment_records")
    op.drop_table("risk_assessment_records")
