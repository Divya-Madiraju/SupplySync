"""Add alert_rules and alert_evaluation_events tables for PR #77."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0046_alert_rules_foundation"
down_revision = "0045_ml_sustainability"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alert_rules",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("domain", sa.String(length=32), nullable=False),
        sa.Column("metric_key", sa.String(length=64), nullable=False),
        sa.Column("operator", sa.String(length=12), nullable=False),
        sa.Column("threshold_value", sa.Float(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("cooldown_minutes", sa.Integer(), nullable=False),
        sa.Column("channels_json", sa.Text(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alert_rules_org", "alert_rules", ["organization_id"])
    op.create_index("ix_alert_rules_domain", "alert_rules", ["domain"])

    op.create_table(
        "alert_evaluation_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("rule_id", sa.String(length=36), nullable=False),
        sa.Column("domain", sa.String(length=32), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("dedup_key", sa.String(length=180), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rule_id"], ["alert_rules.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alert_eval_events_org", "alert_evaluation_events", ["organization_id"])
    op.create_index("ix_alert_eval_events_rule", "alert_evaluation_events", ["rule_id"])
    op.create_index("ix_alert_eval_events_dedup", "alert_evaluation_events", ["dedup_key"])


def downgrade() -> None:
    op.drop_index("ix_alert_eval_events_dedup", table_name="alert_evaluation_events")
    op.drop_index("ix_alert_eval_events_rule", table_name="alert_evaluation_events")
    op.drop_index("ix_alert_eval_events_org", table_name="alert_evaluation_events")
    op.drop_table("alert_evaluation_events")
    op.drop_index("ix_alert_rules_domain", table_name="alert_rules")
    op.drop_index("ix_alert_rules_org", table_name="alert_rules")
    op.drop_table("alert_rules")
