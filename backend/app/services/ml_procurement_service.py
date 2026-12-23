"""Procurement Intelligence Service: Reorder Timing, Supplier Selection & PO Cost Anomaly Detection."""

from __future__ import annotations

import statistics
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.procurement import PurchaseOrder, PurchaseOrderItem
from app.models.product import Product
from app.models.quality import QualityInspection
from app.models.shipment import Shipment
from app.models.supplier import Supplier
from app.models.warehouse_inventory import InventoryItem, StockMovement
from app.schemas.intelligence import (
    ProcurementCostAnomaly,
    ProcurementIntelligenceResponse,
    PurchaseRecommendationItem,
    SupplierPriceComparisonItem,
)
from app.services.ml_optimization_service import compute_inventory_optimization


def compute_procurement_intelligence(
    db: Session,
    *,
    organization_id: str,
) -> ProcurementIntelligenceResponse:
    """Predict purchase requirements, rank suppliers on price + reliability, and flag PO cost anomalies."""
    suppliers = list(
        db.scalars(select(Supplier).where(Supplier.organization_id == organization_id)).all()
    )
    pos = list(
        db.scalars(select(PurchaseOrder).where(PurchaseOrder.organization_id == organization_id)).all()
    )
    po_items = list(
        db.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.organization_id == organization_id)).all()
    )
    products = {
        p.id: p
        for p in db.scalars(select(Product).where(Product.organization_id == organization_id)).all()
    }
    shipments = list(
        db.scalars(select(Shipment).where(Shipment.organization_id == organization_id)).all()
    )
    inspections = list(
        db.scalars(select(QualityInspection).where(QualityInspection.organization_id == organization_id)).all()
    )

    po_by_id = {p.id: p for p in pos}
    # Map supplier -> observed unit prices & benchmark per product
    sup_prices: dict[str, list[float]] = {}
    prod_prices: dict[str, list[float]] = {}
    for item in po_items:
        po = po_by_id.get(item.purchase_order_id)
        price = float(item.unit_price or 0)
        if price <= 0:
            continue
        if po:
            sup_prices.setdefault(po.supplier_id, []).append(price)
        if item.product_id:
            prod_prices.setdefault(item.product_id, []).append(price)

    all_avg_price = (
        statistics.mean([p for plist in sup_prices.values() for p in plist])
        if any(sup_prices.values())
        else 50.0
    )

    # Supplier rankings combining price competitiveness + delivery OTIF + quality pass rate
    raw_rankings: list[tuple[Supplier, int, float, float, float, float]] = []
    for s in suppliers:
        s_pos = [p for p in pos if p.supplier_id == s.id]
        s_po_ids = {p.id for p in s_pos}
        s_ships = [sh for sh in shipments if sh.purchase_order_id in s_po_ids]
        delayed = sum(1 for sh in s_ships if sh.status == "delayed")
        otif_score = ((len(s_ships) - delayed) / len(s_ships)) * 100.0 if s_ships else 85.0

        s_insp = [qi for qi in inspections if qi.supplier_id == s.id]
        tot_insp = sum(int(qi.inspected_quantity or 0) for qi in s_insp)
        tot_rej = sum(int(qi.rejected_quantity or 0) for qi in s_insp)
        quality_score = ((tot_insp - tot_rej) / tot_insp) * 100.0 if tot_insp > 0 else 90.0

        reliability = round(0.55 * otif_score + 0.45 * quality_score, 2)
        avg_p = statistics.mean(sup_prices[s.id]) if sup_prices.get(s.id) else all_avg_price
        price_ratio = all_avg_price / max(avg_p, 0.01)
        price_score = round(min(100.0, max(20.0, price_ratio * 70.0)), 2)
        composite = round(0.45 * price_score + 0.55 * reliability, 2)
        raw_rankings.append((s, len(s_pos), round(avg_p, 2), price_score, reliability, composite))

    raw_rankings.sort(key=lambda r: r[5], reverse=True)
    supplier_rankings = [
        SupplierPriceComparisonItem(
            supplier_id=r[0].id,
            supplier_name=r[0].name,
            po_count=r[1],
            avg_unit_price=r[2],
            price_competitiveness_score=r[3],
            reliability_score=r[4],
            composite_score=r[5],
            recommended_rank=idx + 1,
        )
        for idx, r in enumerate(raw_rankings)
    ]

    best_supplier = supplier_rankings[0] if supplier_rankings else None

    # Reuse inventory optimization engine for reorder timing & quantity recommendations
    inv_opt = compute_inventory_optimization(db, organization_id=organization_id)
    today = datetime.now(timezone.utc).date()
    recommendations: list[PurchaseRecommendationItem] = []
    projected_savings = 0.0
    total_spend_est = 0.0

    for item in inv_opt.items:
        days_of_cover = round(
            item.current_on_hand / max(item.estimated_daily_demand, 0.1), 1
        )
        prod = products.get(item.product_id)
        lt = prod.lead_time_days if prod else 7

        if item.stock_status_action == "reorder_now" or days_of_cover <= lt * 1.4:
            if item.current_on_hand <= item.recommended_safety_stock:
                urgency = "critical"
            elif days_of_cover <= lt:
                urgency = "high"
            else:
                urgency = "planned"

            lead_buffer_days = max(0, int(days_of_cover - lt))
            order_by = today + timedelta(days=lead_buffer_days)
            qty = max(item.recommended_eoq, item.recommended_reorder_point - item.current_on_hand + item.recommended_safety_stock)
            unit_est = item.unit_cost
            if prod_prices.get(item.product_id):
                min_observed = min(prod_prices[item.product_id])
                if min_observed < unit_est:
                    projected_savings += round((unit_est - min_observed) * qty, 2)
                    unit_est = min_observed
            order_tot = round(qty * unit_est, 2)
            total_spend_est += order_tot
            recommendations.append(
                PurchaseRecommendationItem(
                    product_id=item.product_id,
                    sku=item.sku,
                    product_name=item.product_name,
                    warehouse_id=item.warehouse_id,
                    current_stock=item.current_on_hand,
                    days_of_cover=days_of_cover,
                    lead_time_days=lt,
                    recommended_order_qty=qty,
                    urgency=urgency,
                    suggested_order_by=order_by,
                    recommended_supplier_id=best_supplier.supplier_id if best_supplier else None,
                    recommended_supplier_name=best_supplier.supplier_name if best_supplier else None,
                    estimated_unit_cost=round(unit_est, 2),
                    estimated_order_total=order_tot,
                )
            )

    # Detect PO line price anomalies vs catalog unit_cost or product historical median
    anomalies: list[ProcurementCostAnomaly] = []
    for line in po_items:
        po = po_by_id.get(line.purchase_order_id)
        if not po:
            continue
        price = float(line.unit_price or 0)
        prod = products.get(line.product_id or "")
        hist_list = prod_prices.get(line.product_id or "", [])
        if prod and float(prod.unit_cost or 0) > 0:
            benchmark = float(prod.unit_cost)
        elif len(hist_list) >= 2:
            benchmark = float(statistics.median(hist_list))
        else:
            continue
        if benchmark <= 0:
            continue
        variance_pct = round(((price - benchmark) / benchmark) * 100.0, 2)
        if abs(variance_pct) >= 25.0:
            sev = "critical" if variance_pct >= 50.0 else "high" if variance_pct >= 25.0 else "medium"
            direction = "above" if variance_pct > 0 else "below"
            anomalies.append(
                ProcurementCostAnomaly(
                    po_id=po.id,
                    po_number=po.po_number,
                    sku_snapshot=line.sku_snapshot,
                    unit_price=round(price, 2),
                    benchmark_unit_price=round(benchmark, 2),
                    variance_pct=variance_pct,
                    severity=sev,
                    explanation=(
                        f"PO {po.po_number} line {line.sku_snapshot} unit price (${price:.2f}) is "
                        f"{abs(variance_pct):.1f}% {direction} benchmark (${benchmark:.2f})."
                    ),
                )
            )

    recommendations.sort(key=lambda r: r.days_of_cover)
    anomalies.sort(key=lambda a: abs(a.variance_pct), reverse=True)
    return ProcurementIntelligenceResponse(
        total_reorder_recommendations=len(recommendations),
        total_estimated_procurement_spend=round(total_spend_est, 2),
        projected_savings_amount=round(projected_savings, 2),
        purchase_recommendations=recommendations,
        supplier_rankings=supplier_rankings,
        cost_anomalies=anomalies,
    )
