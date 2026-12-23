"""Enterprise Business Intelligence & Cross-Domain Analytics service layer."""

from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analytics import CustomDashboardConfig, KpiSnapshot
from app.models.auth import User
from app.models.coldchain import TemperatureExcursionAlert
from app.models.compliance import ComplianceViolation
from app.models.freight import FreightInvoice, TransportationExpense
from app.models.procurement import PurchaseOrder
from app.models.quality import CorrectiveActionRequest
from app.models.shipment import Shipment
from app.models.supplier import Supplier
from app.models.traceability import ProductRecall
from app.models.warehouse_inventory import InventoryItem, StockMovement, Warehouse
from app.schemas.analytics import (
    CustomDashboardCreate,
    CustomDashboardResponse,
    ExecutiveBiOverviewResponse,
    KpiSnapshotCreate,
    KpiSnapshotResponse,
    RiskIndicatorsSummary,
)
from app.services.auth_service import record_audit_event


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _in_date_range(dt: datetime | date | None, start_date: date | None, end_date: date | None) -> bool:
    if dt is None:
        return start_date is None and end_date is None
    d = dt.date() if isinstance(dt, datetime) else dt
    if start_date and d < start_date:
        return False
    if end_date and d > end_date:
        return False
    return True


def get_executive_bi_overview(
    db: Session,
    *,
    organization_id: str,
    start_date: date | None = None,
    end_date: date | None = None,
    warehouse_id: str | None = None,
    supplier_id: str | None = None,
) -> ExecutiveBiOverviewResponse:
    sup_stmt = select(Supplier).where(Supplier.organization_id == organization_id)
    if supplier_id:
        sup_stmt = sup_stmt.where(Supplier.id == supplier_id)
    suppliers = db.execute(sup_stmt).scalars().all()

    po_stmt = select(PurchaseOrder).where(PurchaseOrder.organization_id == organization_id)
    if supplier_id:
        po_stmt = po_stmt.where(PurchaseOrder.supplier_id == supplier_id)
    pos = [
        p
        for p in db.execute(po_stmt).scalars().all()
        if _in_date_range(p.order_date, start_date, end_date)
    ]

    shp_stmt = select(Shipment).where(Shipment.organization_id == organization_id)
    if warehouse_id:
        shp_stmt = shp_stmt.where(
            (Shipment.source_warehouse_id == warehouse_id)
            | (Shipment.destination_warehouse_id == warehouse_id)
        )
    if supplier_id:
        shp_stmt = shp_stmt.where(Shipment.supplier_id == supplier_id)
    shipments = [
        s
        for s in db.execute(shp_stmt).scalars().all()
        if _in_date_range(s.created_at, start_date, end_date)
    ]

    wh_stmt = select(Warehouse).where(Warehouse.organization_id == organization_id)
    if warehouse_id:
        wh_stmt = wh_stmt.where(Warehouse.id == warehouse_id)
    warehouses = db.execute(wh_stmt).scalars().all()

    inv_stmt = select(InventoryItem).where(InventoryItem.organization_id == organization_id)
    if warehouse_id:
        inv_stmt = inv_stmt.where(InventoryItem.warehouse_id == warehouse_id)
    inv_items = db.execute(inv_stmt).scalars().all()

    mov_stmt = select(StockMovement).where(StockMovement.organization_id == organization_id)
    if warehouse_id:
        mov_stmt = mov_stmt.where(StockMovement.warehouse_id == warehouse_id)
    movements = [
        m
        for m in db.execute(mov_stmt).scalars().all()
        if _in_date_range(m.created_at, start_date, end_date)
    ]

    finv_stmt = select(FreightInvoice).where(FreightInvoice.organization_id == organization_id)
    finvs = [
        f
        for f in db.execute(finv_stmt).scalars().all()
        if _in_date_range(f.invoice_date, start_date, end_date)
    ]
    exp_stmt = select(TransportationExpense).where(
        TransportationExpense.organization_id == organization_id
    )
    expenses = [
        e
        for e in db.execute(exp_stmt).scalars().all()
        if _in_date_range(e.expense_date, start_date, end_date)
    ]

    open_capas = (
        db.execute(
            select(CorrectiveActionRequest).where(
                CorrectiveActionRequest.organization_id == organization_id,
                CorrectiveActionRequest.status != "closed",
            )
        )
        .scalars()
        .all()
    )
    open_violations = (
        db.execute(
            select(ComplianceViolation).where(
                ComplianceViolation.organization_id == organization_id,
                ComplianceViolation.status != "resolved",
            )
        )
        .scalars()
        .all()
    )
    open_excursions = (
        db.execute(
            select(TemperatureExcursionAlert).where(
                TemperatureExcursionAlert.organization_id == organization_id,
                TemperatureExcursionAlert.status == "open",
            )
        )
        .scalars()
        .all()
    )
    active_recalls = (
        db.execute(
            select(ProductRecall).where(
                ProductRecall.organization_id == organization_id,
                ProductRecall.status.notin_(["resolved", "closed"]),
            )
        )
        .scalars()
        .all()
    )

    active_shipments = [s for s in shipments if s.status != "cancelled"]
    in_transit = [
        s
        for s in active_shipments
        if s.status in {"allocated", "dispatched", "in_transit", "at_hub", "out_for_delivery"}
    ]
    delayed = [s for s in active_shipments if s.status == "delayed"]
    delivered = [s for s in active_shipments if s.status == "delivered"]

    otd_pct = (
        round(((len(active_shipments) - len(delayed)) / len(active_shipments)) * 100.0, 2)
        if active_shipments
        else 100.0
    )

    durations: list[float] = []
    for s in delivered:
        d1 = _ensure_utc(s.actual_dispatch_at)
        d2 = _ensure_utc(s.actual_delivery_at)
        if d1 and d2 and d2 >= d1:
            durations.append((d2 - d1).total_seconds() / 3600.0)
    avg_hours = round(sum(durations) / len(durations), 2) if durations else None

    total_cap = sum(w.total_capacity_units for w in warehouses)
    occupied = sum(w.occupied_units for w in warehouses)
    wh_util = round((occupied / total_cap) * 100.0, 2) if total_cap > 0 else 0.0

    outbound_units = sum(abs(m.quantity_delta) for m in movements if m.quantity_delta < 0)
    on_hand_units = sum(i.quantity_on_hand for i in inv_items)
    turnover = round(outbound_units / on_hand_units, 2) if on_hand_units > 0 else 0.0

    low_stock_count = sum(1 for i in inv_items if i.quantity_on_hand <= i.reorder_point)
    status_breakdown: dict[str, int] = {}
    for s in shipments:
        status_breakdown[s.status] = status_breakdown.get(s.status, 0) + 1

    proc_spend = sum((p.total_amount for p in pos if p.status != "cancelled"), Decimal("0.00"))
    log_spend = sum((f.billed_amount for f in finvs), Decimal("0.00")) + sum(
        (e.amount for e in expenses), Decimal("0.00")
    )

    return ExecutiveBiOverviewResponse(
        total_suppliers=len(suppliers),
        active_suppliers=sum(1 for s in suppliers if s.is_active),
        total_purchase_orders=len(pos),
        pending_purchase_orders=sum(
            1 for p in pos if p.status in {"draft", "pending_approval", "ordered"}
        ),
        total_shipments=len(shipments),
        in_transit_shipments=len(in_transit),
        delayed_shipments=len(delayed),
        on_time_delivery_pct=otd_pct,
        avg_delivery_hours=avg_hours,
        warehouse_utilization_pct=wh_util,
        inventory_turnover_ratio=turnover,
        procurement_expenditure=proc_spend,
        logistics_expenditure=log_spend,
        risk_indicators=RiskIndicatorsSummary(
            delayed_shipments=len(delayed),
            open_capa_requests=len(open_capas),
            open_compliance_violations=len(open_violations),
            open_cold_chain_excursions=len(open_excursions),
            active_product_recalls=len(active_recalls),
            low_stock_skus=low_stock_count,
        ),
        shipment_status_breakdown=status_breakdown,
    )


def export_overview_csv(overview: ExecutiveBiOverviewResponse) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Metric", "Value"])
    flat = overview.model_dump()
    for k, v in flat.items():
        if isinstance(v, dict):
            for sk, sv in v.items():
                writer.writerow([f"{k}.{sk}", sv])
        else:
            writer.writerow([k, v])
    return buf.getvalue()


def list_custom_dashboards(
    db: Session, *, organization_id: str
) -> list[CustomDashboardResponse]:
    rows = (
        db.execute(
            select(CustomDashboardConfig)
            .where(CustomDashboardConfig.organization_id == organization_id)
            .order_by(CustomDashboardConfig.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        CustomDashboardResponse(
            id=r.id,
            organization_id=r.organization_id,
            name=r.name,
            description=r.description,
            layout=json.loads(r.layout_json or "{}"),
            filters=json.loads(r.filters_json or "{}"),
            is_default=r.is_default,
            created_at=r.created_at,
        )
        for r in rows
    ]


def create_custom_dashboard(
    db: Session, *, organization_id: str, actor: User, payload: CustomDashboardCreate
) -> CustomDashboardResponse:
    cfg = CustomDashboardConfig(
        organization_id=organization_id,
        name=payload.name,
        description=payload.description,
        layout_json=json.dumps(payload.layout),
        filters_json=json.dumps(payload.filters),
        is_default=payload.is_default,
        created_by_user_id=actor.id,
    )
    db.add(cfg)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="analytics.dashboard_saved",
        entity_type="custom_dashboard_config",
        entity_id=cfg.id,
    )
    db.commit()
    db.refresh(cfg)
    return CustomDashboardResponse(
        id=cfg.id,
        organization_id=cfg.organization_id,
        name=cfg.name,
        description=cfg.description,
        layout=payload.layout,
        filters=payload.filters,
        is_default=cfg.is_default,
        created_at=cfg.created_at,
    )


def list_kpi_snapshots(db: Session, *, organization_id: str) -> list[KpiSnapshotResponse]:
    rows = (
        db.execute(
            select(KpiSnapshot)
            .where(KpiSnapshot.organization_id == organization_id)
            .order_by(KpiSnapshot.captured_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        KpiSnapshotResponse(
            id=r.id,
            organization_id=r.organization_id,
            snapshot_name=r.snapshot_name,
            period_start=r.period_start,
            period_end=r.period_end,
            metrics=json.loads(r.metrics_json),
            captured_at=r.captured_at,
        )
        for r in rows
    ]


def create_kpi_snapshot(
    db: Session, *, organization_id: str, actor: User, payload: KpiSnapshotCreate
) -> KpiSnapshotResponse:
    overview = get_executive_bi_overview(
        db,
        organization_id=organization_id,
        start_date=payload.period_start,
        end_date=payload.period_end,
        warehouse_id=payload.warehouse_id,
        supplier_id=payload.supplier_id,
    )
    snap = KpiSnapshot(
        organization_id=organization_id,
        snapshot_name=payload.snapshot_name,
        period_start=payload.period_start,
        period_end=payload.period_end,
        metrics_json=overview.model_dump_json(),
        created_by_user_id=actor.id,
    )
    db.add(snap)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="analytics.snapshot_captured",
        entity_type="kpi_snapshot",
        entity_id=snap.id,
    )
    db.commit()
    db.refresh(snap)
    return KpiSnapshotResponse(
        id=snap.id,
        organization_id=snap.organization_id,
        snapshot_name=snap.snapshot_name,
        period_start=snap.period_start,
        period_end=snap.period_end,
        metrics=json.loads(snap.metrics_json),
        captured_at=snap.captured_at,
    )
