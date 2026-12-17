"""Driver profiles and driver compliance documents tables.

Revision ID: 0011_drivers
Revises: 0010_fleet_vehicles
Create Date: 2026-12-17 06:35:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011_drivers"
down_revision: Union[str, None] = "0010_fleet_vehicles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "drivers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("employee_code", sa.String(length=40), nullable=False),
        sa.Column("full_name", sa.String(length=140), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("license_number", sa.String(length=64), nullable=False),
        sa.Column("license_class", sa.String(length=24), nullable=False),
        sa.Column("license_expiry_date", sa.Date(), nullable=False),
        sa.Column("availability_status", sa.String(length=24), nullable=False),
        sa.Column("safety_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("on_time_rate", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "employee_code", name="uq_drivers_org_code"),
    )
    op.create_index("ix_drivers_availability_status", "drivers", ["availability_status"], unique=False)
    op.create_index("ix_drivers_organization_id", "drivers", ["organization_id"], unique=False)

    op.create_table(
        "driver_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("driver_id", sa.String(length=36), nullable=False),
        sa.Column("document_type", sa.String(length=40), nullable=False),
        sa.Column("document_number", sa.String(length=64), nullable=False),
        sa.Column("issued_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_driver_documents_driver_id", "driver_documents", ["driver_id"], unique=False)
    op.create_index("ix_driver_documents_organization_id", "driver_documents", ["organization_id"], unique=False)


def downgrade() -> None:
    op.drop_table("driver_documents")
    op.drop_table("drivers")
