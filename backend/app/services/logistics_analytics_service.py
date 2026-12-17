"""Service layer for Transportation & Logistics Analytics."""

from __future__ import annotations

from collections import defaultdict
from datetime import timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.delivery import Delivery, DeliveryException
from app.models.fleet import FuelRecord, Vehicle, VehicleMaintenanceRecord
from app.models.freight import FreightInvoice, TransportationExpense
from app.models.route import Route
from app.models.shipment import Shipment, ShipmentException
from app.models.transportation import Transporter
from app.schemas.logistics_analytics import (
    ExpenseByTypeItem,
    LogisticsAlertItem,
    LogisticsDashboardResponse,
    TransportationAnalyticsResponse,
    TransporterAnalyticsItem,
)
from app.services.fleet_service import list_driver_compliance_alerts


def _ensure_utc(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def get_transportation_analytics(
    db: Session, *, organization_id: str
) -> TransportationAnalyticsResponse:
    shipments = list(
        db.execute(select(Shipment).where(Shipment.organization_id == organization_id))
        .scalars()
        .all()
    )
    routes = list(
        db.execute(select(Route).where(Route.organization_id == organization_id))
        .scalars()
        .all()
    )
    vehicles = list(
        db.execute(select(Vehicle).where(Vehicle.organization_id == organization_id, Vehicle.is_active.is_(True)))
        .scalars()
        .all()
    )
    fuel = list(
        db.execute(select(FuelRecord).where(FuelRecord.organization_id == organization_id))
        .scalars()
        .all()
    )
    maint = list(
        db.execute(select(VehicleMaintenanceRecord).where(VehicleMaintenanceRecord.organization_id == organization_id))
        .scalars()
        .all()
    )
    invoices = list(
        db.execute(select(FreightInvoice).where(FreightInvoice.organization_id == organization_id))
        .scalars()
        .all()
    )
    expenses = list(
        db.execute(select(TransportationExpense).where(TransportationExpense.organization_id == organization_id))
        .scalars()
        .all()
    )
    transporters = list(
        db.execute(select(Transporter).where(Transporter.organization_id == organization_id))
        .scalars()
        .all()
    )

    active_shipments = [s for s in shipments if s.status != "cancelled"]
    delivered = [s for s in active_shipments if s.status == "delivered"]
    delayed = [s for s in active_shipments if s.status == "delayed"]
    in_transit = [
        s for s in active_shipments if s.status in {"dispatched", "in_transit", "at_hub", "out_for_delivery"}
    ]

    transit_hours: list[float] = []
    for s in delivered:
        d1 = _ensure_utc(s.actual_dispatch_at)
        d2 = _ensure_utc(s.actual_delivery_at)
        if d1 and d2 and d2 >= d1:
            transit_hours.append((d2 - d1).total_seconds() / 3600.0)

    otd_pct = (
        round(((len(active_shipments) - len(delayed)) / len(active_shipments)) * 100, 2)
        if active_shipments
        else 100.0
    )

    assigned_v = sum(1 for v in vehicles if v.status == "assigned")
    fleet_util = round((assigned_v / len(vehicles)) * 100, 2) if vehicles else 0.0

    eff_values = [float(f.efficiency_km_per_liter) for f in fuel if f.efficiency_km_per_liter is not None]
    avg_eff = round(sum(eff_values) / len(eff_values), 2) if eff_values else None

    exp_buckets: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for e in expenses:
        exp_buckets[e.expense_type] += e.amount

    transporter_items: list[TransporterAnalyticsItem] = []
    for t in transporters:
        matched = [s for s in active_shipments if s.carrier_name == t.name]
        t_delayed = sum(1 for s in matched if s.status == "delayed")
        t_otd = (
            (Decimal(len(matched) - t_delayed) / Decimal(len(matched)) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if matched
            else t.on_time_pct
        )
        transporter_items.append(
            TransporterAnalyticsItem(
                transporter_id=t.id,
                code=t.code,
                name=t.name,
                matched_shipments=len(matched),
                delayed_shipments=t_delayed,
                on_time_pct=t_otd,
                base_rate_per_km=t.base_rate_per_km,
            )
        )

    return TransportationAnalyticsResponse(
        total_shipments=len(shipments),
        in_transit_shipments=len(in_transit),
        delivered_shipments=len(delivered),
        delayed_shipments=len(delayed),
        on_time_delivery_pct=otd_pct,
        avg_transit_hours=round(sum(transit_hours) / len(transit_hours), 2) if transit_hours else None,
        total_routes=len(routes),
        optimized_routes=sum(1 for r in routes if r.is_optimized),
        total_planned_distance_km=sum((r.total_distance_km for r in routes), Decimal("0.00")),
        total_estimated_route_cost=sum((r.estimated_cost for r in routes), Decimal("0.00")),
        fleet_utilization_pct=fleet_util,
        total_fuel_cost=sum((f.total_cost for f in fuel), Decimal("0.00")),
        total_maintenance_cost=sum((m.cost for m in maint), Decimal("0.00")),
        avg_fuel_efficiency_km_per_l=avg_eff,
        total_freight_billed=sum((i.billed_amount for i in invoices), Decimal("0.00")),
        total_transport_expenses=sum((e.amount for e in expenses), Decimal("0.00")),
        expenses_by_type=[
            ExpenseByTypeItem(expense_type=k, total_amount=v)
            for k, v in sorted(exp_buckets.items())
        ],
        transporter_performance=transporter_items,
    )


def get_logistics_dashboard(
    db: Session, *, organization_id: str
) -> LogisticsDashboardResponse:
    analytics = get_transportation_analytics(db, organization_id=organization_id)
    deliveries = list(
        db.execute(select(Delivery).where(Delivery.organization_id == organization_id))
        .scalars()
        .all()
    )
    open_shp_exc = list(
        db.execute(
            select(ShipmentException).where(
                ShipmentException.organization_id == organization_id,
                ShipmentException.status != "resolved",
            )
        )
        .scalars()
        .all()
    )
    open_dlv_exc = list(
        db.execute(
            select(DeliveryException).where(
                DeliveryException.organization_id == organization_id,
                DeliveryException.status == "open",
            )
        )
        .scalars()
        .all()
    )
    disputed_inv = list(
        db.execute(
            select(FreightInvoice).where(
                FreightInvoice.organization_id == organization_id,
                FreightInvoice.audit_status == "disputed",
            )
        )
        .scalars()
        .all()
    )
    compliance_alerts = list_driver_compliance_alerts(db, organization_id=organization_id, days_ahead=30)

    alerts: list[LogisticsAlertItem] = []
    for exc in open_shp_exc[:5]:
        alerts.append(
            LogisticsAlertItem(
                category="shipment_exception",
                severity=exc.severity,
                title=f"Shipment exception ({exc.exception_type}): {exc.description[:80]}",
                reference_id=exc.shipment_id,
            )
        )
    for exc in open_dlv_exc[:5]:
        alerts.append(
            LogisticsAlertItem(
                category="delivery_exception",
                severity=exc.severity,
                title=f"Delivery exception ({exc.exception_type}): {exc.description[:80]}",
                reference_id=exc.delivery_id,
            )
        )
    for inv in disputed_inv[:5]:
        alerts.append(
            LogisticsAlertItem(
                category="freight_dispute",
                severity="high",
                title=f"Disputed freight invoice {inv.invoice_number} (variance {inv.variance_amount} {inv.currency})",
                reference_id=inv.id,
            )
        )
    for ca in compliance_alerts[:5]:
        alerts.append(
            LogisticsAlertItem(
                category="driver_compliance",
                severity="high" if ca.days_remaining <= 7 else "medium",
                title=f"Driver {ca.full_name} {ca.alert_type} expires in {ca.days_remaining}d",
                reference_id=ca.driver_id,
            )
        )

    return LogisticsDashboardResponse(
        analytics=analytics,
        active_deliveries=sum(
            1 for d in deliveries if d.status in {"assigned", "out_for_delivery", "rescheduled"}
        ),
        pending_deliveries=sum(1 for d in deliveries if d.status == "scheduled"),
        open_shipment_exceptions=len(open_shp_exc),
        open_delivery_exceptions=len(open_dlv_exc),
        disputed_freight_invoices=len(disputed_inv),
        expiring_driver_credentials=len(compliance_alerts),
        attention_alerts=alerts,
    )
