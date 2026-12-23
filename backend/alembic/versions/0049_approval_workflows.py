"""Add workflow_definitions, workflow_instances, workflow_step_actions for PR #83."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0049_approval_workflows"
down_revision = "0048_webhook_email_channels"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workflow_definitions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("min_amount_for_two_step", sa.Numeric(16, 2), nullable=False),
        sa.Column("level1_permission", sa.String(length=64), nullable=False),
        sa.Column("level2_permission", sa.String(length=64), nullable=False),
        sa.Column("require_distinct_approvers", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workflow_defs_org", "workflow_definitions", ["organization_id"])
    op.create_index("ix_workflow_defs_entity", "workflow_definitions", ["entity_type"])

    op.create_table(
        "workflow_instances",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("definition_id", sa.String(length=36), nullable=True),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column("entity_reference", sa.String(length=80), nullable=False),
        sa.Column("requested_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("current_state", sa.String(length=32), nullable=False),
        sa.Column("required_levels", sa.Integer(), nullable=False),
        sa.Column("current_level", sa.Integer(), nullable=False),
        sa.Column("amount_snapshot", sa.Numeric(16, 2), nullable=False),
        sa.Column("last_actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["definition_id"], ["workflow_definitions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["last_actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workflow_inst_org", "workflow_instances", ["organization_id"])
    op.create_index("ix_workflow_inst_entity", "workflow_instances", ["entity_type", "entity_id"])
    op.create_index("ix_workflow_inst_state", "workflow_instances", ["current_state"])

    op.create_table(
        "workflow_step_actions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("instance_id", sa.String(length=36), nullable=False),
        sa.Column("step_level", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("from_state", sa.String(length=32), nullable=False),
        sa.Column("to_state", sa.String(length=32), nullable=False),
        sa.Column("actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["instance_id"], ["workflow_instances.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workflow_actions_org", "workflow_step_actions", ["organization_id"])
    op.create_index("ix_workflow_actions_inst", "workflow_step_actions", ["instance_id"])


def downgrade() -> None:
    op.drop_index("ix_workflow_actions_inst", table_name="workflow_step_actions")
    op.drop_index("ix_workflow_actions_org", table_name="workflow_step_actions")
    op.drop_table("workflow_step_actions")
    op.drop_index("ix_workflow_inst_state", table_name="workflow_instances")
    op.drop_index("ix_workflow_inst_entity", table_name="workflow_instances")
    op.drop_index("ix_workflow_inst_org", table_name="workflow_instances")
    op.drop_table("workflow_instances")
    op.drop_index("ix_workflow_defs_entity", table_name="workflow_definitions")
    op.drop_index("ix_workflow_defs_org", table_name="workflow_definitions")
    op.drop_table("workflow_definitions")
