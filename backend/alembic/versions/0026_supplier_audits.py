"""Add supplier_audits and compliance_violations tables.

Revision ID: 0026_supplier_audits
Revises: 0025_certification_tracking
Create Date: 2026-12-17 17:20:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0026_supplier_audits"
down_revision: Union[str, None] = "0025_certification_tracking"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "supplier_audits",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("audit_number", sa.String(length=50), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=False),
        sa.Column("audit_type", sa.String(length=32), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("completed_date", sa.Date(), nullable=True),
        sa.Column("lead_auditor", sa.String(length=120), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("findings_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "audit_number", name="uq_sup_audit_org_num"),
    )
    op.create_index("ix_supplier_audits_organization_id", "supplier_audits", ["organization_id"], unique=False)
    op.create_index("ix_supplier_audits_supplier_id", "supplier_audits", ["supplier_id"], unique=False)

    op.create_table(
        "compliance_violations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("audit_id", sa.String(length=36), nullable=True),
        sa.Column("supplier_id", sa.String(length=36), nullable=False),
        sa.Column("rule_id", sa.String(length=36), nullable=True),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("corrective_action", sa.Text(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["audit_id"], ["supplier_audits.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["rule_id"], ["compliance_rules.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_compliance_violations_organization_id", "compliance_violations", ["organization_id"], unique=False)
    op.create_index("ix_compliance_violations_supplier_id", "compliance_violations", ["supplier_id"], unique=False)


def downgrade() -> None:
    op.drop_table("compliance_violations")
    op.drop_table("supplier_audits")
