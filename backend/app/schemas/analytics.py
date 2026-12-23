"""Pydantic schemas for Enterprise Business Intelligence & KPI Snapshots."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class RiskIndicatorsSummary(BaseModel):
    delayed_shipments: int
    open_capa_requests: int
    open_compliance_violations: int
    open_cold_chain_excursions: int
    active_product_recalls: int
    low_stock_skus: int


class ExecutiveBiOverviewResponse(BaseModel):
    total_suppliers: int
    active_suppliers: int
    total_purchase_orders: int
    pending_purchase_orders: int
    total_shipments: int
    in_transit_shipments: int
    delayed_shipments: int
    on_time_delivery_pct: float
    avg_delivery_hours: Optional[float] = None
    warehouse_utilization_pct: float
    inventory_turnover_ratio: float
    procurement_expenditure: Decimal
    logistics_expenditure: Decimal
    risk_indicators: RiskIndicatorsSummary
    shipment_status_breakdown: dict[str, int]


class CustomDashboardCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=255)
    layout: dict[str, Any] = Field(default_factory=dict)
    filters: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False


class CustomDashboardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    name: str
    description: Optional[str]
    layout: dict[str, Any]
    filters: dict[str, Any]
    is_default: bool
    created_at: datetime


class KpiSnapshotCreate(BaseModel):
    snapshot_name: str = Field(min_length=2, max_length=120)
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    warehouse_id: Optional[str] = None
    supplier_id: Optional[str] = None


class KpiSnapshotResponse(BaseModel):
    id: str
    organization_id: str
    snapshot_name: str
    period_start: Optional[date]
    period_end: Optional[date]
    metrics: dict[str, Any]
    captured_at: datetime


class SupplierComparisonMetric(BaseModel):
    supplier_id: str
    code: str
    name: str
    category: str
    country: str
    risk_level: str
    compliance_status: str
    total_orders: int
    total_spend: Decimal
    shipment_count: int
    delayed_shipments: int
    on_time_delivery_pct: float
    avg_delivery_delay_hours: float
    inspected_units: int
    rejected_units: int
    defect_rate_pct: float
    sla_observations: int
    sla_breaches: int
    sla_compliance_pct: float
    composite_reliability_score: float


class SupplierAnalyticsComparisonResponse(BaseModel):
    total_suppliers: int
    avg_on_time_pct: float
    avg_defect_rate_pct: float
    top_performers: list[str]
    delay_risk_suppliers: list[str]
    suppliers: list[SupplierComparisonMetric]


class MonthlySpendPoint(BaseModel):
    month: str
    po_count: int
    spend_amount: Decimal


class SupplierSpendShare(BaseModel):
    supplier_id: str
    supplier_name: str
    spend_amount: Decimal
    share_pct: float


class DepartmentBudgetMetric(BaseModel):
    fiscal_year: int
    department: str
    allocated_amount: Decimal
    committed_amount: Decimal
    spent_amount: Decimal
    utilization_pct: float


class ProcurementBiAnalyticsResponse(BaseModel):
    total_po_count: int
    total_spend: Decimal
    avg_po_value: Decimal
    po_approval_avg_hours: float
    hhi_concentration_index: float
    invoice_variance_total: Decimal
    cost_savings_opportunity: Decimal
    monthly_spend_trend: list[MonthlySpendPoint]
    top_supplier_shares: list[SupplierSpendShare]
    budget_utilization: list[DepartmentBudgetMetric]


class WarehouseInventoryBiMetric(BaseModel):
    warehouse_id: str
    warehouse_code: str
    warehouse_name: str
    region: str | None
    total_skus: int
    total_units_on_hand: Decimal
    total_units_reserved: Decimal
    inventory_valuation: Decimal
    capacity_utilization_pct: float
    low_stock_skus: int
    overstock_skus: int
    turnover_ratio: float


class ExpiringLotSummary(BaseModel):
    inventory_item_id: str
    warehouse_id: str
    product_id: str
    lot_number: str | None
    expiry_date: date
    days_to_expiry: int
    quantity_on_hand: Decimal
    valuation_at_risk: Decimal


class InventoryBiAnalyticsResponse(BaseModel):
    total_inventory_valuation: Decimal
    total_units_on_hand: Decimal
    total_units_reserved: Decimal
    total_sku_positions: int
    low_stock_count: int
    overstock_count: int
    expiring_within_30d_count: int
    overall_turnover_ratio: float
    avg_warehouse_utilization_pct: float
    stock_health_breakdown: dict[str, int]
    warehouses: list[WarehouseInventoryBiMetric]
    expiring_lots: list[ExpiringLotSummary]
