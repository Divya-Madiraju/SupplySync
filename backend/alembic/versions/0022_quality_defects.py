"""Add quality_defects table.

Revision ID: 0022_quality_defects
Revises: 0021_quality_inspections
Create Date: 2026-12-17 16:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0022_quality_defects"
down_revision: Union[str, None] = "0021_quality_inspections"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "quality_defects",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("inspection_id", sa.String(length=36), nullable=False),
        sa.Column("defect_code", sa.String(length=48), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("affected_quantity", sa.Integer(), nullable=False),
        sa.Column("quarantine_required", sa.Boolean(), nullable=False),
        sa.Column("non_conformance_status", sa.String(length=24), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("root_cause", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["inspection_id"], ["quality_inspections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_quality_defects_inspection_id", "quality_defects", ["inspection_id"], unique=False)
    op.create_index("ix_quality_defects_organization_id", "quality_defects", ["organization_id"], unique=False)


def downgrade() -> None:
    op.drop_table("quality_defects")
