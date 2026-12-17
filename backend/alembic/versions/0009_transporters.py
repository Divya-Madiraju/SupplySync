"""Transporters and transport contracts tables.

Revision ID: 0009_transporters
Revises: 0008_shipment_milestones
Create Date: 2026-12-17 06:15:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_transporters"
down_revision: Union[str, None] = "0008_shipment_milestones"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "transporters",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("service_modes", sa.String(length=120), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=True),
        sa.Column("contact_email", sa.String(length=255), nullable=True),
        sa.Column("contact_phone", sa.String(length=40), nullable=True),
        sa.Column("base_rate_per_km", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("on_time_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("rating", sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code", name="uq_transporters_org_code"),
    )
    op.create_index("ix_transporters_organization_id", "transporters", ["organization_id"], unique=False)

    op.create_table(
        "transport_contracts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=False),
        sa.Column("contract_number", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("committed_capacity_shipments", sa.Integer(), nullable=False),
        sa.Column("rate_per_km", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("sla_on_time_target_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("terms_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "contract_number", name="uq_transport_contracts_org_num"),
    )
    op.create_index("ix_transport_contracts_organization_id", "transport_contracts", ["organization_id"], unique=False)
    op.create_index("ix_transport_contracts_transporter_id", "transport_contracts", ["transporter_id"], unique=False)


def downgrade() -> None:
    op.drop_table("transport_contracts")
    op.drop_table("transporters")
