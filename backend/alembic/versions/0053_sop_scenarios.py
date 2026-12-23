"""Add scenario_simulations and scenario_simulation_results tables (PR #98)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0053_sop_scenarios"
down_revision = "0052_customer_orders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scenario_simulations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("scenario_type", sa.String(length=48), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("demand_delta_pct", sa.Float(), nullable=False),
        sa.Column("lead_time_delta_days", sa.Integer(), nullable=False),
        sa.Column("supplier_capacity_pct", sa.Float(), nullable=False),
        sa.Column("warehouse_capacity_pct", sa.Float(), nullable=False),
        sa.Column("inventory_shock_pct", sa.Float(), nullable=False),
        sa.Column("safety_stock_multiplier", sa.Float(), nullable=False),
        sa.Column("procurement_cost_delta_pct", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sop_scenarios_org", "scenario_simulations", ["organization_id"])
    op.create_index("ix_sop_scenarios_type", "scenario_simulations", ["scenario_type"])
    op.create_index("ix_sop_scenarios_status", "scenario_simulations", ["status"])

    op.create_table(
        "scenario_simulation_results",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("scenario_id", sa.String(length=36), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("baseline_daily_demand", sa.Float(), nullable=False),
        sa.Column("projected_daily_demand", sa.Float(), nullable=False),
        sa.Column("projected_total_demand", sa.Float(), nullable=False),
        sa.Column("available_inventory_units", sa.Integer(), nullable=False),
        sa.Column("effective_safety_stock_units", sa.Integer(), nullable=False),
        sa.Column("projected_inventory_runway_days", sa.Float(), nullable=False),
        sa.Column("stockout_risk_score", sa.Float(), nullable=False),
        sa.Column("stockout_risk_tier", sa.String(length=20), nullable=False),
        sa.Column("recommended_procurement_units", sa.Integer(), nullable=False),
        sa.Column("supplier_disruption_impact_score", sa.Float(), nullable=False),
        sa.Column("projected_warehouse_utilization_pct", sa.Float(), nullable=False),
        sa.Column("estimated_mitigation_cost", sa.Numeric(16, 2), nullable=False),
        sa.Column("methodology_note", sa.Text(), nullable=False),
        sa.Column("sku_impacts_json", sa.Text(), nullable=False),
        sa.Column("recommendations_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenario_simulations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sop_results_org", "scenario_simulation_results", ["organization_id"])
    op.create_index("ix_sop_results_scen", "scenario_simulation_results", ["scenario_id"])


def downgrade() -> None:
    op.drop_index("ix_sop_results_scen", table_name="scenario_simulation_results")
    op.drop_index("ix_sop_results_org", table_name="scenario_simulation_results")
    op.drop_table("scenario_simulation_results")
    op.drop_index("ix_sop_scenarios_status", table_name="scenario_simulations")
    op.drop_index("ix_sop_scenarios_type", table_name="scenario_simulations")
    op.drop_index("ix_sop_scenarios_org", table_name="scenario_simulations")
    op.drop_table("scenario_simulations")
