"""Inventory Optimization Intelligence: Safety Stock, Dynamic ROP, EOQ & Rebalancing."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.warehouse_inventory import InventoryItem, StockMovement, Warehouse
from app.schemas.intelligence import (
    InventoryOptimizationItem,
    InventoryOptimizationResponse,
    WarehouseRebalanceSuggestion,
)

_Z_TABLE = [
    (0.99, 2.326),
    (0.98, 2.054),
    (0.95, 1.645),
    (0.90, 1.282),
    (0.85, 1.036),
]


def _z_score(service_level: float) -> float:
    for lvl, z in _Z_TABLE:
        if service_level >= lvl:
            return z
    return 0.842


def compute_inventory_optimization(
    db: Session,
    *,
    organization_id: str,
    warehouse_id: str | None = None,
    service_level: float = 0.95,
    holding_rate: float = 0.22,
    fixed_order_cost: float = 75.0,
) -> InventoryOptimizationResponse:
    """Compute EOQ, statistical safety stock, dynamic ROP, carrying costs, and warehouse transfers."""
    inv_stmt = select(InventoryItem).where(InventoryItem.organization_id == organization_id)
    if warehouse_id:
        inv_stmt = inv_stmt.where(InventoryItem.warehouse_id == warehouse_id)
    items = list(db.scalars(inv_stmt).all())

    wh_map = {
        w.id: w
        for w in db.scalars(select(Warehouse).where(Warehouse.organization_id == organization_id)).all()
    }
    prod_map = {
        p.id: p
        for p in db.scalars(select(Product).where(Product.organization_id == organization_id)).all()
    }

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    mov_stmt = select(StockMovement).where(StockMovement.organization_id == organization_id)
    movements = db.scalars(mov_stmt).all()

    daily_outbound: dict[tuple[str, str], list[float]] = {}
    for m in movements:
        ts = m.created_at.replace(tzinfo=timezone.utc) if m.created_at.tzinfo is None else m.created_at
        if ts >= cutoff and float(m.quantity_delta or 0) < 0:
            key = (m.warehouse_id, m.product_id)
            daily_outbound.setdefault(key, []).append(abs(float(m.quantity_delta)))

    z = _z_score(service_level)
    opt_items: list[InventoryOptimizationItem] = []
    total_carrying = 0.0
    potential_savings = 0.0
    reorder_now_cnt = 0
    overstock_cnt = 0

    for item in items:
        wh = wh_map.get(item.warehouse_id)
        prod = prod_map.get(item.product_id)
        lead_time = max(1, int(prod.lead_time_days if prod else 7))
        ucost = float(item.unit_cost or (prod.unit_cost if prod else 10.0) or 10.0)
        ucost = max(ucost, 0.5)

        obs = daily_outbound.get((item.warehouse_id, item.product_id), [])
        if obs:
            total_obs = float(sum(obs))
            avg_daily = max(0.25, total_obs / 30.0)
            sigma_daily = max(avg_daily * 0.35, float(np.std(obs))) if len(obs) > 1 else avg_daily * 0.4
        else:
            # Conservative baseline inferred from SKU reorder policy when movement log is empty
            base_rop = float(item.reorder_point or (prod.reorder_point if prod else 20) or 20)
            avg_daily = max(0.5, base_rop / max(lead_time, 1))
            sigma_daily = avg_daily * 0.35

        rec_ss = max(1, int(math.ceil(z * sigma_daily * math.sqrt(lead_time))))
        rec_rop = max(rec_ss + 1, int(math.ceil(avg_daily * lead_time + rec_ss)))
        annual_demand = max(12.0, avg_daily * 365.0)
        holding_cost_per_unit = max(0.05, ucost * holding_rate)
        rec_eoq = max(1, int(math.ceil(math.sqrt((2.0 * annual_demand * fixed_order_cost) / holding_cost_per_unit))))

        qoh = int(item.quantity_on_hand or 0)
        carrying_cost = round(qoh * ucost * holding_rate, 2)
        total_carrying += carrying_cost

        target_max = max(rec_rop + rec_eoq, int(item.max_stock_level or 0) if item.max_stock_level else rec_rop + rec_eoq)
        excess = max(0, qoh - target_max)
        if excess > 0:
            overstock_cnt += 1
            potential_savings += round(excess * ucost * holding_rate, 2)

        if qoh <= 0:
            shortage_risk = 98.0
        elif qoh <= rec_ss:
            shortage_risk = 88.0
        elif qoh <= rec_rop:
            ratio = (rec_rop - qoh) / max(rec_rop - rec_ss, 1)
            shortage_risk = round(50.0 + 35.0 * min(1.0, ratio), 2)
        else:
            shortage_risk = round(max(4.0, 45.0 * (rec_rop / max(qoh, 1))), 2)

        if qoh <= rec_rop:
            action = "reorder_now"
            reorder_now_cnt += 1
            note = f"On-hand ({qoh}) <= dynamic ROP ({rec_rop}); place EOQ order of {rec_eoq} units."
        elif excess > 0:
            action = "reduce_excess"
            note = f"{excess} unit(s) above target envelope ({target_max}); pause replenishment or rebalance."
        else:
            action = "optimal"
            note = f"Stock ({qoh}) within optimal safety stock ({rec_ss}) and EOQ ({rec_eoq}) bounds."

        opt_items.append(
            InventoryOptimizationItem(
                inventory_item_id=item.id,
                warehouse_id=item.warehouse_id,
                warehouse_code=wh.code if wh else "UNKNOWN",
                product_id=item.product_id,
                sku=prod.sku if prod else "SKU",
                product_name=prod.name if prod else "Product",
                current_on_hand=qoh,
                current_reorder_point=int(item.reorder_point or 0),
                current_safety_stock=int(item.safety_stock or 0),
                unit_cost=round(ucost, 2),
                estimated_daily_demand=round(avg_daily, 3),
                demand_std_dev=round(sigma_daily, 3),
                recommended_safety_stock=rec_ss,
                recommended_reorder_point=rec_rop,
                recommended_eoq=rec_eoq,
                annual_carrying_cost=carrying_cost,
                shortage_risk_score=shortage_risk,
                overstock_excess_units=excess,
                stock_status_action=action,
                recommendation_note=note,
            )
        )

    # Identify cross-warehouse rebalancing opportunities for the same SKU
    by_product: dict[str, list[InventoryOptimizationItem]] = {}
    for row in opt_items:
        by_product.setdefault(row.product_id, []).append(row)

    rebalance: list[WarehouseRebalanceSuggestion] = []
    for prod_id, rows in by_product.items():
        if len(rows) < 2:
            continue
        donors = [r for r in rows if r.overstock_excess_units > 0]
        receivers = [r for r in rows if r.stock_status_action == "reorder_now"]
        for d in donors:
            avail = d.overstock_excess_units
            for rec in receivers:
                if avail <= 0 or d.warehouse_id == rec.warehouse_id:
                    continue
                need = max(1, rec.recommended_reorder_point - rec.current_on_hand + rec.recommended_safety_stock)
                transfer_qty = min(avail, need)
                if transfer_qty > 0:
                    rebalance.append(
                        WarehouseRebalanceSuggestion(
                            from_warehouse_id=d.warehouse_id,
                            to_warehouse_id=rec.warehouse_id,
                            product_id=prod_id,
                            sku=d.sku,
                            suggested_transfer_qty=transfer_qty,
                            rationale=(
                                f"Transfer {transfer_qty} units of {d.sku} from surplus {d.warehouse_code} "
                                f"to low-stock {rec.warehouse_code} (shortage risk {rec.shortage_risk_score}%)."
                            ),
                        )
                    )
                    avail -= transfer_qty

    opt_items.sort(key=lambda i: i.shortage_risk_score, reverse=True)
    return InventoryOptimizationResponse(
        service_level_target=service_level,
        holding_cost_rate=holding_rate,
        fixed_order_cost=fixed_order_cost,
        total_items_analyzed=len(opt_items),
        reorder_now_count=reorder_now_cnt,
        overstock_items_count=overstock_cnt,
        total_annual_carrying_cost=round(total_carrying, 2),
        estimated_holding_savings=round(potential_savings, 2),
        items=opt_items,
        rebalance_suggestions=rebalance,
    )
