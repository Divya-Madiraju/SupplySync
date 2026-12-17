"""Add ContractSLA and ContractSLAMetric tables.

Revision ID: 0020_contract_sla_monitoring
Revises: 0019_contract_lifecycle
Create Date: 2026-12-17 15:20:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0020_contract_sla_monitoring"
down_revision: Union[str, None] = "0019_contract_lifecycle"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "contract_slas",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("contract_id", sa.String(length=36), nullable=False),
        sa.Column("metric_name", sa.String(length=80), nullable=False),
        sa.Column("metric_type", sa.String(length=48), nullable=False),
        sa.Column("target_value", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("comparator", sa.String(length=12), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("penalty_clause", sa.String(length=240), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["contract_id"], ["supplier_contracts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_contract_slas_contract_id", "contract_slas", ["contract_id"], unique=False)
    op.create_index("ix_contract_slas_organization_id", "contract_slas", ["organization_id"], unique=False)

    op.create_table(
        "contract_sla_metrics",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("contract_id", sa.String(length=36), nullable=False),
        sa.Column("sla_id", sa.String(length=36), nullable=False),
        sa.Column("measurement_period", sa.String(length=32), nullable=False),
        sa.Column("observed_value", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("is_breach", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_by_user_id", sa.String(length=36), nullable=True),
        sa.ForeignKeyConstraint(["contract_id"], ["supplier_contracts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sla_id"], ["contract_slas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_contract_sla_metrics_contract_id", "contract_sla_metrics", ["contract_id"], unique=False)
    op.create_index("ix_contract_sla_metrics_organization_id", "contract_sla_metrics", ["organization_id"], unique=False)
    op.create_index("ix_contract_sla_metrics_sla_id", "contract_sla_metrics", ["sla_id"], unique=False)


def downgrade() -> None:
    op.drop_table("contract_sla_metrics")
    op.drop_table("contract_slas")
