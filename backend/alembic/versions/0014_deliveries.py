"""Delivery scheduling and driver assignment tables.

Revision ID: 0014_deliveries
Revises: 0013_routes
Create Date: 2026-12-17 07:05:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0014_deliveries"
down_revision: Union[str, None] = "0013_routes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "deliveries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("delivery_number", sa.String(length=50), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("route_id", sa.String(length=36), nullable=True),
        sa.Column("recipient_name", sa.String(length=160), nullable=False),
        sa.Column("recipient_phone", sa.String(length=40), nullable=True),
        sa.Column("recipient_email", sa.String(length=255), nullable=True),
        sa.Column("delivery_address", sa.String(length=255), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=True),
        sa.Column("country", sa.String(length=80), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("time_window_start", sa.String(length=16), nullable=True),
        sa.Column("time_window_end", sa.String(length=16), nullable=True),
        sa.Column("rescheduled_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("total_units", sa.Integer(), nullable=False),
        sa.Column("delivered_units", sa.Integer(), nullable=False),
        sa.Column("customer_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notification_status", sa.String(length=40), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "delivery_number", name="uq_deliveries_org_num"),
    )
    op.create_index("ix_deliveries_org_status", "deliveries", ["organization_id", "status"], unique=False)
    op.create_index("ix_deliveries_organization_id", "deliveries", ["organization_id"], unique=False)
    op.create_index("ix_deliveries_shipment_id", "deliveries", ["shipment_id"], unique=False)

    op.create_table(
        "delivery_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("delivery_id", sa.String(length=36), nullable=False),
        sa.Column("driver_id", sa.String(length=36), nullable=False),
        sa.Column("vehicle_id", sa.String(length=36), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["delivery_id"], ["deliveries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_delivery_assignments_delivery_id", "delivery_assignments", ["delivery_id"], unique=False)
    op.create_index("ix_delivery_assignments_driver_id", "delivery_assignments", ["driver_id"], unique=False)
    op.create_index("ix_delivery_assignments_organization_id", "delivery_assignments", ["organization_id"], unique=False)


def downgrade() -> None:
    op.drop_table("delivery_assignments")
    op.drop_table("deliveries")
