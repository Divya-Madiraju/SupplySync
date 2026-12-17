"""Supplier profiles, contacts, contracts, and performance evaluation tables.

Revision ID: 0003_supplier_management
Revises: 0002_product_catalog
Create Date: 2026-12-17 05:10:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_supplier_management"
down_revision: Union[str, None] = "0002_product_catalog"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "suppliers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("tier", sa.String(length=24), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=True),
        sa.Column("tax_id", sa.String(length=64), nullable=True),
        sa.Column("payment_terms", sa.String(length=40), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("onboarding_status", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("risk_level", sa.String(length=24), nullable=False),
        sa.Column("compliance_status", sa.String(length=32), nullable=False),
        sa.Column("overall_rating", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code", name="uq_suppliers_org_code"),
    )
    op.create_index("ix_suppliers_name", "suppliers", ["name"], unique=False)
    op.create_index("ix_suppliers_org_status", "suppliers", ["organization_id", "onboarding_status", "risk_level"], unique=False)
    op.create_index("ix_suppliers_organization_id", "suppliers", ["organization_id"], unique=False)

    op.create_table(
        "supplier_contacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("role_title", sa.String(length=80), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_supplier_contacts_organization_id", "supplier_contacts", ["organization_id"], unique=False)
    op.create_index("ix_supplier_contacts_supplier_id", "supplier_contacts", ["supplier_id"], unique=False)

    op.create_table(
        "supplier_contracts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=False),
        sa.Column("contract_number", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("contract_value", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("sla_on_time_target_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("terms_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "contract_number", name="uq_supplier_contracts_org_num"),
    )
    op.create_index("ix_supplier_contracts_organization_id", "supplier_contracts", ["organization_id"], unique=False)
    op.create_index("ix_supplier_contracts_supplier_id", "supplier_contracts", ["supplier_id"], unique=False)

    op.create_table(
        "supplier_performance_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("supplier_id", sa.String(length=36), nullable=False),
        sa.Column("evaluation_period", sa.String(length=32), nullable=False),
        sa.Column("on_time_delivery_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("defect_rate_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("fulfillment_rate_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("avg_delay_days", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("responsiveness_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("cost_competitiveness_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("composite_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_supplier_performance_records_organization_id", "supplier_performance_records", ["organization_id"], unique=False)
    op.create_index("ix_supplier_performance_records_supplier_id", "supplier_performance_records", ["supplier_id"], unique=False)


def downgrade() -> None:
    op.drop_table("supplier_performance_records")
    op.drop_table("supplier_contracts")
    op.drop_table("supplier_contacts")
    op.drop_table("suppliers")
