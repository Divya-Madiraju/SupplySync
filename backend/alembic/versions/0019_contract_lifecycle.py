"""Extend supplier_contracts and add contract lifecycle tables.

Revision ID: 0019_contract_lifecycle
Revises: 0018_freight_invoices
Create Date: 2026-12-17 15:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0019_contract_lifecycle"
down_revision: Union[str, None] = "0018_freight_invoices"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "supplier_contracts",
        sa.Column("category", sa.String(length=64), nullable=False, server_default="master_supply"),
    )
    op.add_column(
        "supplier_contracts",
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "supplier_contracts",
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="draft"),
    )
    op.add_column(
        "supplier_contracts",
        sa.Column("approved_by_user_id", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "supplier_contracts",
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "supplier_contracts",
        sa.Column("renewal_notice_days", sa.Integer(), nullable=False, server_default="30"),
    )
    op.add_column(
        "supplier_contracts",
        sa.Column("auto_renew", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "supplier_contracts",
        sa.Column("risk_level", sa.String(length=24), nullable=False, server_default="low"),
    )
    op.add_column(
        "supplier_contracts",
        sa.Column("parent_contract_id", sa.String(length=36), nullable=True),
    )

    op.create_table(
        "contract_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("contract_id", sa.String(length=36), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("change_summary", sa.String(length=240), nullable=False),
        sa.Column("terms_text", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["contract_id"], ["supplier_contracts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("contract_id", "version_number", name="uq_contract_ver_num"),
    )
    op.create_index("ix_contract_versions_contract_id", "contract_versions", ["contract_id"], unique=False)
    op.create_index("ix_contract_versions_organization_id", "contract_versions", ["organization_id"], unique=False)

    op.create_table(
        "contract_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("contract_id", sa.String(length=36), nullable=False),
        sa.Column("document_type", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_url", sa.String(length=500), nullable=True),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=True),
        sa.Column("uploaded_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["contract_id"], ["supplier_contracts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_contract_documents_contract_id", "contract_documents", ["contract_id"], unique=False)
    op.create_index("ix_contract_documents_organization_id", "contract_documents", ["organization_id"], unique=False)

    op.create_table(
        "contract_audit_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("contract_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("summary", sa.String(length=255), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["contract_id"], ["supplier_contracts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_contract_audit_events_contract_id", "contract_audit_events", ["contract_id"], unique=False)
    op.create_index("ix_contract_audit_events_organization_id", "contract_audit_events", ["organization_id"], unique=False)


def downgrade() -> None:
    op.drop_table("contract_audit_events")
    op.drop_table("contract_documents")
    op.drop_table("contract_versions")
    for col in (
        "parent_contract_id",
        "risk_level",
        "auto_renew",
        "renewal_notice_days",
        "approved_at",
        "approved_by_user_id",
        "approval_status",
        "version_number",
        "category",
    ):
        op.drop_column("supplier_contracts", col)
