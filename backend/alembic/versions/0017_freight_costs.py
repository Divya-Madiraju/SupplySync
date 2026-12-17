"""Freight rates and transportation expenses tables.

Revision ID: 0017_freight_costs
Revises: 0016_delivery_exceptions
Create Date: 2026-12-17 07:35:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0017_freight_costs"
down_revision: Union[str, None] = "0016_delivery_exceptions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "freight_rates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("rate_name", sa.String(length=140), nullable=False),
        sa.Column("origin_region", sa.String(length=80), nullable=False),
        sa.Column("destination_region", sa.String(length=80), nullable=False),
        sa.Column("transport_mode", sa.String(length=24), nullable=False),
        sa.Column("base_fee", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("rate_per_km", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("rate_per_kg", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("fuel_surcharge_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_freight_rates_organization_id", "freight_rates", ["organization_id"], unique=False)
    op.create_index("ix_freight_rates_transporter_id", "freight_rates", ["transporter_id"], unique=False)

    op.create_table(
        "transportation_expenses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("vehicle_id", sa.String(length=36), nullable=True),
        sa.Column("expense_type", sa.String(length=32), nullable=False),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("distance_km", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transportation_expenses_organization_id", "transportation_expenses", ["organization_id"], unique=False)
    op.create_index("ix_transportation_expenses_shipment_id", "transportation_expenses", ["shipment_id"], unique=False)
    op.create_index("ix_transportation_expenses_vehicle_id", "transportation_expenses", ["vehicle_id"], unique=False)


def downgrade() -> None:
    op.drop_table("transportation_expenses")
    op.drop_table("freight_rates")
