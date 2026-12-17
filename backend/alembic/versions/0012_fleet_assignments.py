"""Fleet assignment table linking vehicles, drivers, and shipments.

Revision ID: 0012_fleet_assignments
Revises: 0011_drivers
Create Date: 2026-12-17 06:45:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_fleet_assignments"
down_revision: Union[str, None] = "0011_drivers"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fleet_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("vehicle_id", sa.String(length=36), nullable=False),
        sa.Column("driver_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expected_return_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fleet_assignments_driver_id", "fleet_assignments", ["driver_id"], unique=False)
    op.create_index("ix_fleet_assignments_organization_id", "fleet_assignments", ["organization_id"], unique=False)
    op.create_index("ix_fleet_assignments_shipment_id", "fleet_assignments", ["shipment_id"], unique=False)
    op.create_index("ix_fleet_assignments_status", "fleet_assignments", ["status"], unique=False)
    op.create_index("ix_fleet_assignments_vehicle_id", "fleet_assignments", ["vehicle_id"], unique=False)


def downgrade() -> None:
    op.drop_table("fleet_assignments")
