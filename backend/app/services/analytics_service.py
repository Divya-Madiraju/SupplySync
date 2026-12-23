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
from app.models.contract import ContractSLAMetric
from app.models.finance import InvoiceReconciliation
from app.models.freight import FreightInvoice, TransportationExpense
from app.models.procurement import ProcurementBudget, PurchaseOrder
from app.models.quality import CorrectiveActionRequest, QualityInspection
from app.models.shipment import Shipment
from app.models.supplier import Supplier, SupplierContract
from app.models.traceability import ProductRecall
from app.models.warehouse_inventory import InventoryItem, StockMovement, Warehouse
from app.schemas.analytics import (
    CustomDashboardCreate,
    CustomDashboardResponse,
    DepartmentBudgetMetric,
    ExecutiveBiOverviewResponse,
    ExpiringLotSummary,
    InventoryBiAnalyticsResponse,
    KpiSnapshotCreate,
    KpiSnapshotResponse,
    MonthlySpendPoint,
    ProcurementBiAnalyticsResponse,
    RiskIndicatorsSummary,
    SupplierAnalyticsComparisonResponse,
    SupplierComparisonMetric,
    SupplierSpendShare,
    WarehouseInventoryBiMetric,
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
        po_ids = [p.id for p in pos]
        shp_stmt = (
            shp_stmt.where(Shipment.purchase_order_id.in_(po_ids))
            if po_ids
            else shp_stmt.where(Shipment.id.is_(None))
        )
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


def get_supplier_comparative_analytics(
    db: Session,
    *,
    organization_id: str,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
) -> SupplierAnalyticsComparisonResponse:
    sup_stmt = select(Supplier).where(Supplier.organization_id == organization_id)
    if category:
        sup_stmt = sup_stmt.where(Supplier.category == category)
    suppliers = db.execute(sup_stmt.order_by(Supplier.name.asc())).scalars().all()

    all_pos = (
        db.execute(select(PurchaseOrder).where(PurchaseOrder.organization_id == organization_id))
        .scalars()
        .all()
    )
    pos = [p for p in all_pos if _in_date_range(p.order_date, start_date, end_date)]
    po_supplier_map = {p.id: p.supplier_id for p in all_pos}
    shipments = [
        s
        for s in db.execute(select(Shipment).where(Shipment.organization_id == organization_id))
        .scalars()
        .all()
        if _in_date_range(s.created_at, start_date, end_date)
    ]
    inspections = [
        q
        for q in db.execute(
            select(QualityInspection).where(QualityInspection.organization_id == organization_id)
        )
        .scalars()
        .all()
        if _in_date_range(q.inspected_at, start_date, end_date)
    ]
    contracts = (
        db.execute(
            select(SupplierContract).where(SupplierContract.organization_id == organization_id)
        )
        .scalars()
        .all()
    )
    sla_metrics = (
        db.execute(
            select(ContractSLAMetric).where(ContractSLAMetric.organization_id == organization_id)
        )
        .scalars()
        .all()
    )

    contract_supplier_map = {c.id: c.supplier_id for c in contracts}
    rows: list[SupplierComparisonMetric] = []

    for s in suppliers:
        s_pos = [p for p in pos if p.supplier_id == s.id and p.status != "cancelled"]
        s_shps = [
            sh
            for sh in shipments
            if po_supplier_map.get(sh.purchase_order_id) == s.id and sh.status != "cancelled"
        ]
        delayed = [sh for sh in s_shps if sh.status == "delayed"]

        delay_hours: list[float] = []
        for sh in s_shps:
            est = _ensure_utc(sh.expected_delivery_at)
            act = _ensure_utc(sh.actual_delivery_at)
            if est and act and act > est:
                delay_hours.append((act - est).total_seconds() / 3600.0)
        avg_delay = round(sum(delay_hours) / len(delay_hours), 2) if delay_hours else 0.0
        otd_pct = (
            round(((len(s_shps) - len(delayed)) / len(s_shps)) * 100.0, 2) if s_shps else 100.0
        )

        s_insps = [q for q in inspections if q.supplier_id == s.id]
        insp_qty = sum(q.inspected_quantity for q in s_insps)
        rej_qty = sum(q.rejected_quantity for q in s_insps)
        defect_pct = round((rej_qty / insp_qty) * 100.0, 2) if insp_qty > 0 else 0.0

        s_slas = [m for m in sla_metrics if contract_supplier_map.get(m.contract_id) == s.id]
        breaches = sum(1 for m in s_slas if m.is_breach)
        sla_pct = (
            round(((len(s_slas) - breaches) / len(s_slas)) * 100.0, 2) if s_slas else 100.0
        )

        composite = round(
            0.45 * otd_pct + 0.30 * max(0.0, 100.0 - defect_pct) + 0.25 * sla_pct, 2
        )

        rows.append(
            SupplierComparisonMetric(
                supplier_id=s.id,
                code=s.code,
                name=s.name,
                category=s.category,
                country=s.country,
                risk_level=s.risk_level,
                compliance_status=s.compliance_status,
                total_orders=len(s_pos),
                total_spend=sum((p.total_amount for p in s_pos), Decimal("0.00")),
                shipment_count=len(s_shps),
                delayed_shipments=len(delayed),
                on_time_delivery_pct=otd_pct,
                avg_delivery_delay_hours=avg_delay,
                inspected_units=insp_qty,
                rejected_units=rej_qty,
                defect_rate_pct=defect_pct,
                sla_observations=len(s_slas),
                sla_breaches=breaches,
                sla_compliance_pct=sla_pct,
                composite_reliability_score=composite,
            )
        )

    rows.sort(key=lambda r: r.composite_reliability_score, reverse=True)
    avg_otd = round(sum(r.on_time_delivery_pct for r in rows) / len(rows), 2) if rows else 100.0
    avg_def = round(sum(r.defect_rate_pct for r in rows) / len(rows), 2) if rows else 0.0
    top_performers = [r.name for r in rows if r.composite_reliability_score >= 90.0][:5]
    delay_risk = [
        r.name for r in rows if r.delayed_shipments > 0 or r.on_time_delivery_pct < 85.0
    ]

    return SupplierAnalyticsComparisonResponse(
        total_suppliers=len(rows),
        avg_on_time_pct=avg_otd,
        avg_defect_rate_pct=avg_def,
        top_performers=top_performers,
        delay_risk_suppliers=delay_risk,
        suppliers=rows,
    )


def get_procurement_bi_analytics(
    db: Session,
    *,
    organization_id: str,
    start_date: date | None = None,
    end_date: date | None = None,
    supplier_id: str | None = None,
) -> ProcurementBiAnalyticsResponse:
    po_stmt = select(PurchaseOrder).where(
        PurchaseOrder.organization_id == organization_id,
        PurchaseOrder.status != "cancelled",
    )
    if supplier_id:
        po_stmt = po_stmt.where(PurchaseOrder.supplier_id == supplier_id)
    pos = [
        p
        for p in db.execute(po_stmt).scalars().all()
        if _in_date_range(p.order_date, start_date, end_date)
    ]

    sup_map = {
        s.id: s.name
        for s in db.execute(
            select(Supplier).where(Supplier.organization_id == organization_id)
        )
        .scalars()
        .all()
    }
    budgets = (
        db.execute(
            select(ProcurementBudget).where(ProcurementBudget.organization_id == organization_id)
        )
        .scalars()
        .all()
    )
    recons = (
        db.execute(
            select(InvoiceReconciliation).where(
                InvoiceReconciliation.organization_id == organization_id,
                InvoiceReconciliation.reconciliation_type == "purchase_3way",
            )
        )
        .scalars()
        .all()
    )

    total_spend = sum((p.total_amount for p in pos), Decimal("0.00"))
    avg_po = (total_spend / Decimal(len(pos))).quantize(Decimal("0.01")) if pos else Decimal("0.00")

    approval_hours: list[float] = []
    monthly_map: dict[str, tuple[int, Decimal]] = {}
    sup_spend: dict[str, Decimal] = {}
    for p in pos:
        mk = p.order_date.strftime("%Y-%m")
        cnt, amt = monthly_map.get(mk, (0, Decimal("0.00")))
        monthly_map[mk] = (cnt + 1, amt + p.total_amount)
        sup_spend[p.supplier_id] = sup_spend.get(p.supplier_id, Decimal("0.00")) + p.total_amount
        c_at = _ensure_utc(p.created_at)
        a_at = _ensure_utc(p.approved_at)
        if c_at and a_at and a_at >= c_at:
            approval_hours.append((a_at - c_at).total_seconds() / 3600.0)

    monthly_trend = [
        MonthlySpendPoint(month=m, po_count=v[0], spend_amount=v[1])
        for m, v in sorted(monthly_map.items())
    ]

    shares: list[SupplierSpendShare] = []
    hhi = 0.0
    for sid, amt in sorted(sup_spend.items(), key=lambda item: item[1], reverse=True):
        pct = float((amt / total_spend) * Decimal("100")) if total_spend > 0 else 0.0
        hhi += pct * pct
        shares.append(
            SupplierSpendShare(
                supplier_id=sid,
                supplier_name=sup_map.get(sid, sid),
                spend_amount=amt,
                share_pct=round(pct, 2),
            )
        )

    budget_rows = [
        DepartmentBudgetMetric(
            fiscal_year=b.fiscal_year,
            department=b.department,
            allocated_amount=b.allocated_amount,
            committed_amount=b.committed_amount,
            spent_amount=b.spent_amount,
            utilization_pct=round(
                float(((b.spent_amount + b.committed_amount) / b.allocated_amount) * Decimal("100"))
                if b.allocated_amount > 0
                else 0.0,
                2,
            ),
        )
        for b in budgets
    ]

    variance_total = sum((r.variance_amount for r in recons), Decimal("0.00"))
    # Estimate addressable savings from supplier consolidation (if HHI high) + overcharge variance recovery
    consolidation_rate = Decimal("0.03") if len(shares) > 1 and hhi < 5000 else Decimal("0.05")
    savings_opp = (
        (total_spend * consolidation_rate) + max(Decimal("0.00"), variance_total)
    ).quantize(Decimal("0.01"))

    return ProcurementBiAnalyticsResponse(
        total_po_count=len(pos),
        total_spend=total_spend,
        avg_po_value=avg_po,
        po_approval_avg_hours=round(sum(approval_hours) / len(approval_hours), 2)
        if approval_hours
        else 0.0,
        hhi_concentration_index=round(hhi, 2),
        invoice_variance_total=variance_total,
        cost_savings_opportunity=savings_opp,
        monthly_spend_trend=monthly_trend,
        top_supplier_shares=shares[:10],
        budget_utilization=budget_rows,
    )


def get_inventory_bi_analytics(
    db: Session,
    *,
    organization_id: str,
    warehouse_id: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> InventoryBiAnalyticsResponse:
    """Compute multi-warehouse inventory valuation, turnover, stock health, and expiring lot analytics."""
    wh_stmt = select(Warehouse).where(Warehouse.organization_id == organization_id)
    if warehouse_id:
        wh_stmt = wh_stmt.where(Warehouse.id == warehouse_id)
    warehouses = db.scalars(wh_stmt).all()

    inv_stmt = select(InventoryItem).where(InventoryItem.organization_id == organization_id)
    if warehouse_id:
        inv_stmt = inv_stmt.where(InventoryItem.warehouse_id == warehouse_id)
    items = db.scalars(inv_stmt).all()

    mov_stmt = select(StockMovement).where(StockMovement.organization_id == organization_id)
    if warehouse_id:
        mov_stmt = mov_stmt.where(StockMovement.warehouse_id == warehouse_id)
    movements = [
        m
        for m in db.scalars(mov_stmt).all()
        if _in_date_range(m.created_at, start_date, end_date)
    ]

    outbound_by_wh: dict[str, Decimal] = {}
    total_outbound = Decimal("0.00")
    for m in movements:
        delta = Decimal(str(m.quantity_delta or 0))
        if delta < 0:
            qty = abs(delta)
            outbound_by_wh[m.warehouse_id] = outbound_by_wh.get(m.warehouse_id, Decimal("0.00")) + qty
            total_outbound += qty

    today = datetime.now(timezone.utc).date()
    total_val = Decimal("0.00")
    total_on_hand = Decimal("0.00")
    total_reserved = Decimal("0.00")
    low_count = 0
    over_count = 0
    healthy_count = 0
    out_of_stock_count = 0
    expiring_lots: list[ExpiringLotSummary] = []

    wh_items: dict[str, list[InventoryItem]] = {w.id: [] for w in warehouses}
    for item in items:
        wh_items.setdefault(item.warehouse_id, []).append(item)
        qoh = Decimal(str(item.quantity_on_hand or 0))
        qres = Decimal(str(item.quantity_reserved or 0))
        ucost = Decimal(str(item.unit_cost or 0))
        val = (qoh * ucost).quantize(Decimal("0.01"))
        total_val += val
        total_on_hand += qoh
        total_reserved += qres

        rop = Decimal(str(item.reorder_point or 0))
        max_lvl = Decimal(str(item.max_stock_level)) if item.max_stock_level is not None else None
        if qoh <= 0:
            out_of_stock_count += 1
            low_count += 1
        elif qoh <= rop:
            low_count += 1
        elif max_lvl is not None and max_lvl > 0 and qoh >= max_lvl:
            over_count += 1
        else:
            healthy_count += 1

        if item.expiry_date is not None:
            exp_d = (
                item.expiry_date.date()
                if isinstance(item.expiry_date, datetime)
                else item.expiry_date
            )
            days_left = (exp_d - today).days
            if days_left <= 30:
                expiring_lots.append(
                    ExpiringLotSummary(
                        inventory_item_id=item.id,
                        warehouse_id=item.warehouse_id,
                        product_id=item.product_id,
                        lot_number=item.lot_number,
                        expiry_date=exp_d,
                        days_to_expiry=days_left,
                        quantity_on_hand=qoh,
                        valuation_at_risk=val,
                    )
                )

    wh_metrics: list[WarehouseInventoryBiMetric] = []
    util_values: list[float] = []
    for w in warehouses:
        w_list = wh_items.get(w.id, [])
        w_on_hand = sum((Decimal(str(i.quantity_on_hand or 0)) for i in w_list), Decimal("0.00"))
        w_res = sum((Decimal(str(i.quantity_reserved or 0)) for i in w_list), Decimal("0.00"))
        w_val = sum(
            ((Decimal(str(i.quantity_on_hand or 0)) * Decimal(str(i.unit_cost or 0))) for i in w_list),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        w_low = sum(1 for i in w_list if Decimal(str(i.quantity_on_hand or 0)) <= Decimal(str(i.reorder_point or 0)))
        w_over = sum(
            1
            for i in w_list
            if i.max_stock_level is not None
            and Decimal(str(i.max_stock_level)) > 0
            and Decimal(str(i.quantity_on_hand or 0)) >= Decimal(str(i.max_stock_level))
        )
        cap_total = float(w.total_capacity_units or 0)
        cap_occ = float(w.occupied_units or 0)
        util_pct = round(min((cap_occ / cap_total) * 100.0, 100.0), 2) if cap_total > 0 else 0.0
        util_values.append(util_pct)
        w_outbound = outbound_by_wh.get(w.id, Decimal("0.00"))
        w_turnover = round(float(w_outbound / w_on_hand), 3) if w_on_hand > 0 else 0.0
        wh_metrics.append(
            WarehouseInventoryBiMetric(
                warehouse_id=w.id,
                warehouse_code=w.code,
                warehouse_name=w.name,
                region=w.region,
                total_skus=len(w_list),
                total_units_on_hand=w_on_hand,
                total_units_reserved=w_res,
                inventory_valuation=w_val,
                capacity_utilization_pct=util_pct,
                low_stock_skus=w_low,
                overstock_skus=w_over,
                turnover_ratio=w_turnover,
            )
        )

    wh_metrics.sort(key=lambda r: r.inventory_valuation, reverse=True)
    expiring_lots.sort(key=lambda r: r.days_to_expiry)
    overall_turnover = round(float(total_outbound / total_on_hand), 3) if total_on_hand > 0 else 0.0
    avg_util = round(sum(util_values) / len(util_values), 2) if util_values else 0.0

    return InventoryBiAnalyticsResponse(
        total_inventory_valuation=total_val.quantize(Decimal("0.01")),
        total_units_on_hand=total_on_hand,
        total_units_reserved=total_reserved,
        total_sku_positions=len(items),
        low_stock_count=low_count,
        overstock_count=over_count,
        expiring_within_30d_count=len(expiring_lots),
        overall_turnover_ratio=overall_turnover,
        avg_warehouse_utilization_pct=avg_util,
        stock_health_breakdown={
            "healthy": healthy_count,
            "low_stock": low_count,
            "overstock": over_count,
            "out_of_stock": out_of_stock_count,
        },
        warehouses=wh_metrics,
        expiring_lots=expiring_lots,
    )
