"""Add corrective_action_requests table.

Revision ID: 0023_corrective_actions_capa
Revises: 0022_quality_defects
Create Date: 2026-12-17 16:20:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0023_corrective_actions_capa"
down_revision: Union[str, None] = "0022_quality_defects"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "corrective_action_requests",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("capa_number", sa.String(length=50), nullable=False),
        sa.Column("inspection_id", sa.String(length=36), nullable=True),
        sa.Column("defect_id", sa.String(length=36), nullable=True),
        sa.Column("supplier_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("priority", sa.String(length=24), nullable=False),
        sa.Column("root_cause_analysis", sa.Text(), nullable=True),
        sa.Column("action_plan", sa.Text(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["defect_id"], ["quality_defects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["inspection_id"], ["quality_inspections.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "capa_number", name="uq_capa_org_num"),
    )
    op.create_index("ix_corrective_action_requests_organization_id", "corrective_action_requests", ["organization_id"], unique=False)
    op.create_index("ix_corrective_action_requests_supplier_id", "corrective_action_requests", ["supplier_id"], unique=False)


def downgrade() -> None:
    op.drop_table("corrective_action_requests")
