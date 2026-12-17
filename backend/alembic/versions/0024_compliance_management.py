"""Add compliance_rules, supplier_compliance_profiles, and compliance_checklists.

Revision ID: 0024_compliance_management
Revises: 0023_corrective_actions_capa
Create Date: 2026-12-17 16:40:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0024_compliance_management"
down_revision: Union[str, None] = "0023_corrective_actions_capa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "compliance_rules",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("rule_code", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("jurisdiction", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "rule_code", name="uq_comp_rule_org_code"),
    )
    op.create_index("ix_compliance_rules_organization_id", "compliance_rules", ["organization_id"], unique=False)

    op.create_table(
        "supplier_compliance_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=False),
        sa.Column("compliance_status", sa.String(length=32), nullable=False),
        sa.Column("risk_classification", sa.String(length=24), nullable=False),
        sa.Column("approval_status", sa.String(length=24), nullable=False),
        sa.Column("checklist_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "supplier_id", name="uq_comp_profile_org_sup"),
    )
    op.create_index("ix_supplier_compliance_profiles_organization_id", "supplier_compliance_profiles", ["organization_id"], unique=False)
    op.create_index("ix_supplier_compliance_profiles_supplier_id", "supplier_compliance_profiles", ["supplier_id"], unique=False)

    op.create_table(
        "compliance_checklists",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("profile_id", sa.String(length=36), nullable=False),
        sa.Column("rule_id", sa.String(length=36), nullable=True),
        sa.Column("criterion_title", sa.String(length=180), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("evidence_notes", sa.Text(), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["profile_id"], ["supplier_compliance_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rule_id"], ["compliance_rules.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_compliance_checklists_organization_id", "compliance_checklists", ["organization_id"], unique=False)
    op.create_index("ix_compliance_checklists_profile_id", "compliance_checklists", ["profile_id"], unique=False)


def downgrade() -> None:
    op.drop_table("compliance_checklists")
    op.drop_table("supplier_compliance_profiles")
    op.drop_table("compliance_rules")
