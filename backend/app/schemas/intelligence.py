"""Pydantic schemas for AI/ML Intelligence Engines."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class DemandForecastRequest(BaseModel):
    product_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    region: Optional[str] = Field(default=None, max_length=80)
    granularity: str = Field(default="weekly", pattern="^(daily|weekly|monthly)$")
    horizon_periods: int = Field(default=8, ge=1, le=90)
    algorithm: str = Field(
        default="gradient_boosting_regressor",
        pattern="^(gradient_boosting_regressor|ridge_regression)$",
    )


class ForecastPeriodPoint(BaseModel):
    period_label: str
    period_start: date
    predicted_demand: float
    lower_bound: float
    upper_bound: float
    is_historical: bool = False
    actual_demand: Optional[float] = None


class DemandForecastResponse(BaseModel):
    id: str
    organization_id: str
    product_id: Optional[str]
    warehouse_id: Optional[str]
    region: Optional[str]
    granularity: str
    horizon_periods: int
    algorithm: str
    uses_synthetic_baseline: bool
    baseline_disclosure: str
    training_sample_count: int
    mae: float
    rmse: float
    mape_pct: float
    trend_direction: str
    seasonality_strength: float
    forecast_points: list[ForecastPeriodPoint]
    feature_importance: dict[str, float]
    metadata: dict[str, Any]
    created_at: datetime


class DelayPredictionRequest(BaseModel):
    shipment_id: Optional[str] = None
    carrier_name: str = Field(default="Standard Freight", max_length=120)
    origin_name: str = Field(default="Primary Warehouse", max_length=160)
    destination_name: str = Field(default="Regional Distribution Center", max_length=160)
    distance_km: float = Field(default=650.0, ge=1.0, le=25000.0)
    weight_kg: float = Field(default=1200.0, ge=0.1, le=500000.0)
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    carrier_historical_delay_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    exception_count: int = Field(default=0, ge=0, le=100)
    algorithm: str = Field(default="random_forest", pattern="^(random_forest|logistic_regression)$")


class DelayContributingFactor(BaseModel):
    feature: str
    impact_weight: float
    explanation: str


class DelayPredictionResponse(BaseModel):
    id: str
    organization_id: str
    shipment_id: Optional[str]
    carrier_name: str
    origin_name: str
    destination_name: str
    delay_probability: float
    predicted_delay_hours: float
    risk_tier: str
    confidence_score: float
    estimated_delivery_at: Optional[datetime]
    model_accuracy: float
    model_f1: float
    model_roc_auc: float
    uses_synthetic_training: bool
    contributing_factors: list[DelayContributingFactor]
    metadata: dict[str, Any]
    created_at: datetime


class SupplierRiskEvaluateRequest(BaseModel):
    supplier_id: Optional[str] = None


class RiskDimensionScore(BaseModel):
    dimension: str
    score: float
    weight: float
    rationale: str


class SupplierRiskAssessmentResponse(BaseModel):
    id: str
    organization_id: str
    scope: str
    supplier_id: Optional[str]
    supplier_name: Optional[str]
    overall_risk_score: float
    risk_tier: str
    dimensions: list[RiskDimensionScore]
    mitigations: list[str]
    vulnerability_summary: str
    created_at: datetime


class SupplyChainRiskSummaryResponse(BaseModel):
    overall_network_risk_score: float
    network_risk_tier: str
    high_risk_supplier_count: int
    single_source_dependency_alerts: list[str]
    warehouse_capacity_bottlenecks: list[str]
    inventory_shortage_risk_skus: int
    open_disruption_signals: int
    prioritized_mitigations: list[str]
    supplier_assessments: list[SupplierRiskAssessmentResponse]


class InventoryOptimizationItem(BaseModel):
    inventory_item_id: str
    warehouse_id: str
    warehouse_code: str
    product_id: str
    sku: str
    product_name: str
    current_on_hand: int
    current_reorder_point: int
    current_safety_stock: int
    unit_cost: float
    estimated_daily_demand: float
    demand_std_dev: float
    recommended_safety_stock: int
    recommended_reorder_point: int
    recommended_eoq: int
    annual_carrying_cost: float
    shortage_risk_score: float
    overstock_excess_units: int
    stock_status_action: str
    recommendation_note: str


class WarehouseRebalanceSuggestion(BaseModel):
    from_warehouse_id: str
    to_warehouse_id: str
    product_id: str
    sku: str
    suggested_transfer_qty: int
    rationale: str


class InventoryOptimizationResponse(BaseModel):
    service_level_target: float
    holding_cost_rate: float
    fixed_order_cost: float
    total_items_analyzed: int
    reorder_now_count: int
    overstock_items_count: int
    total_annual_carrying_cost: float
    estimated_holding_savings: float
    items: list[InventoryOptimizationItem]
    rebalance_suggestions: list[WarehouseRebalanceSuggestion]


class PurchaseRecommendationItem(BaseModel):
    product_id: str
    sku: str
    product_name: str
    warehouse_id: str
    current_stock: int
    days_of_cover: float
    lead_time_days: int
    recommended_order_qty: int
    urgency: str
    suggested_order_by: date
    recommended_supplier_id: Optional[str]
    recommended_supplier_name: Optional[str]
    estimated_unit_cost: float
    estimated_order_total: float


class SupplierPriceComparisonItem(BaseModel):
    supplier_id: str
    supplier_name: str
    po_count: int
    avg_unit_price: float
    price_competitiveness_score: float
    reliability_score: float
    composite_score: float
    recommended_rank: int


class ProcurementCostAnomaly(BaseModel):
    po_id: str
    po_number: str
    sku_snapshot: str
    unit_price: float
    benchmark_unit_price: float
    variance_pct: float
    severity: str
    explanation: str


class ProcurementIntelligenceResponse(BaseModel):
    total_reorder_recommendations: int
    total_estimated_procurement_spend: float
    projected_savings_amount: float
    purchase_recommendations: list[PurchaseRecommendationItem]
    supplier_rankings: list[SupplierPriceComparisonItem]
    cost_anomalies: list[ProcurementCostAnomaly]


class AnomalyAlertUpdate(BaseModel):
    status: str = Field(pattern="^(open|investigating|resolved|dismissed)$")
    investigation_notes: Optional[str] = None


class AnomalyAlertResponse(BaseModel):
    id: str
    organization_id: str
    domain: str
    entity_type: str
    entity_id: str
    anomaly_type: str
    severity: str
    anomaly_score: float
    detection_method: str
    explanation: str
    evidence: dict[str, Any]
    status: str
    investigation_notes: Optional[str]
    detected_at: datetime
    resolved_at: Optional[datetime]


class AnomalyScanResponse(BaseModel):
    newly_detected_count: int
    total_open_alerts: int
    runtime_backend: str
    alerts: list[AnomalyAlertResponse]


class WarehouseEnergyInput(BaseModel):
    warehouse_id: str
    imported_kwh: float = Field(ge=0.0)


class SustainabilityEvaluateRequest(BaseModel):
    report_name: str = Field(default="Supply Chain Carbon Assessment", min_length=2, max_length=140)
    warehouse_energy_imports: list[WarehouseEnergyInput] = Field(default_factory=list)


class RouteEmissionMetric(BaseModel):
    route_id: str
    route_code: str
    route_name: str
    distance_km: float
    estimated_co2e_kg: float
    is_optimized: bool
    potential_savings_kg: float


class WarehouseEmissionMetric(BaseModel):
    warehouse_id: str
    warehouse_code: str
    warehouse_name: str
    energy_kwh: float
    data_source: str
    estimated_co2e_kg: float


class SustainableSupplierMetric(BaseModel):
    supplier_id: str
    supplier_name: str
    compliance_status: str
    sustainability_score: float
    estimated_shipment_co2e_kg: float
    rating_tier: str


class SustainabilityReportResponse(BaseModel):
    id: str
    organization_id: str
    report_name: str
    transport_co2e_kg: float
    warehouse_co2e_kg: float
    total_co2e_kg: float
    avg_fuel_efficiency_km_per_l: float
    emission_factors_used: dict[str, float]
    methodology_disclosure: str
    route_comparisons: list[RouteEmissionMetric]
    warehouse_emissions: list[WarehouseEmissionMetric]
    supplier_scores: list[SustainableSupplierMetric]
    created_at: datetime
