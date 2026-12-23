export interface ScenarioSkuImpact {
  product_id: string;
  sku: string;
  available_units: number;
  safety_stock_target: number;
  projected_demand_units: number;
  runway_days: number;
  shortfall_units: number;
}

export interface ScenarioResult {
  id: string;
  scenario_id: string;
  executed_at: string;
  baseline_daily_demand: number;
  projected_daily_demand: number;
  projected_total_demand: number;
  available_inventory_units: number;
  effective_safety_stock_units: number;
  projected_inventory_runway_days: number;
  stockout_risk_score: number;
  stockout_risk_tier: string;
  recommended_procurement_units: number;
  supplier_disruption_impact_score: number;
  projected_warehouse_utilization_pct: number;
  estimated_mitigation_cost: string;
  methodology_note: string;
  sku_impacts: ScenarioSkuImpact[];
  recommendations: string[];
}

export interface ScenarioSimulation {
  id: string;
  organization_id: string;
  name: string;
  scenario_type: string;
  horizon_days: number;
  demand_delta_pct: number;
  lead_time_delta_days: number;
  supplier_capacity_pct: number;
  warehouse_capacity_pct: number;
  inventory_shock_pct: number;
  safety_stock_multiplier: number;
  procurement_cost_delta_pct: number;
  status: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
  latest_result: ScenarioResult | null;
}

export interface ScenarioComparisonItem {
  scenario_id: string;
  name: string;
  scenario_type: string;
  projected_total_demand: number;
  projected_inventory_runway_days: number;
  stockout_risk_tier: string;
  recommended_procurement_units: number;
  estimated_mitigation_cost: string;
  projected_warehouse_utilization_pct: number;
}
