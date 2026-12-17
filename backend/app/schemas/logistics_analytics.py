"""Pydantic schemas for Transportation & Logistics Analytics."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


class TransporterAnalyticsItem(BaseModel):
    transporter_id: str
    code: str
    name: str
    matched_shipments: int
    delayed_shipments: int
    on_time_pct: Decimal
    base_rate_per_km: Decimal


class ExpenseByTypeItem(BaseModel):
    expense_type: str
    total_amount: Decimal


class TransportationAnalyticsResponse(BaseModel):
    total_shipments: int
    in_transit_shipments: int
    delivered_shipments: int
    delayed_shipments: int
    on_time_delivery_pct: float
    avg_transit_hours: Optional[float]
    total_routes: int
    optimized_routes: int
    total_planned_distance_km: Decimal
    total_estimated_route_cost: Decimal
    fleet_utilization_pct: float
    total_fuel_cost: Decimal
    total_maintenance_cost: Decimal
    avg_fuel_efficiency_km_per_l: Optional[float]
    total_freight_billed: Decimal
    total_transport_expenses: Decimal
    expenses_by_type: list[ExpenseByTypeItem]
    transporter_performance: list[TransporterAnalyticsItem]


class LogisticsAlertItem(BaseModel):
    category: str
    severity: str
    title: str
    reference_id: str


class LogisticsDashboardResponse(BaseModel):
    analytics: TransportationAnalyticsResponse
    active_deliveries: int
    pending_deliveries: int
    open_shipment_exceptions: int
    open_delivery_exceptions: int
    disputed_freight_invoices: int
    expiring_driver_credentials: int
    attention_alerts: list[LogisticsAlertItem]
