"""Sales & Operations Planning (S&OP) & Disruption Scenario Simulator service layer."""

from __future__ import annotations

import json
import math
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.intelligence import DemandForecastResult
from app.models.procurement import PurchaseOrder
from app.models.product import Product
from app.models.sop import ScenarioSimulation, ScenarioSimulationResult
from app.models.supplier import Supplier, SupplierPerformanceRecord
from app.models.warehouse_inventory import InventoryItem, Warehouse
from app.schemas.sop import (
    ScenarioComparisonItem,
    ScenarioComparisonResponse,
    ScenarioCreate,
    ScenarioResponse,
    ScenarioResultResponse,
    ScenarioSkuImpact,
)
from app.services.auth_service import record_audit_event


def _result_to_response(row: ScenarioSimulationResult) -> ScenarioResultResponse:
    return ScenarioResultResponse(
        id=row.id,
        scenario_id=row.scenario_id,
        executed_at=row.executed_at,
        baseline_daily_demand=row.baseline_daily_demand,
        projected_daily_demand=row.projected_daily_demand,
        projected_total_demand=row.projected_total_demand,
        available_inventory_units=row.available_inventory_units,
        effective_safety_stock_units=row.effective_safety_stock_units,
        projected_inventory_runway_days=row.projected_inventory_runway_days,
        stockout_risk_score=row.stockout_risk_score,
        stockout_risk_tier=row.stockout_risk_tier,
        recommended_procurement_units=row.recommended_procurement_units,
        supplier_disruption_impact_score=row.supplier_disruption_impact_score,
        projected_warehouse_utilization_pct=row.projected_warehouse_utilization_pct,
        estimated_mitigation_cost=row.estimated_mitigation_cost,
        methodology_note=row.methodology_note,
        sku_impacts=[ScenarioSkuImpact(**x) for x in json.loads(row.sku_impacts_json or "[]")],
        recommendations=json.loads(row.recommendations_json or "[]"),
    )


def _scenario_to_response(row: ScenarioSimulation) -> ScenarioResponse:
    latest = row.results[0] if row.results else None
    return ScenarioResponse(
        id=row.id,
        organization_id=row.organization_id,
        name=row.name,
        scenario_type=row.scenario_type,
        horizon_days=row.horizon_days,
        demand_delta_pct=row.demand_delta_pct,
        lead_time_delta_days=row.lead_time_delta_days,
        supplier_capacity_pct=row.supplier_capacity_pct,
        warehouse_capacity_pct=row.warehouse_capacity_pct,
        inventory_shock_pct=row.inventory_shock_pct,
        safety_stock_multiplier=row.safety_stock_multiplier,
        procurement_cost_delta_pct=row.procurement_cost_delta_pct,
        status=row.status,
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
        latest_result=_result_to_response(latest) if latest else None,
    )


def list_scenarios(db: Session, *, organization_id: str) -> list[ScenarioResponse]:
    rows = db.scalars(
        select(ScenarioSimulation)
        .where(ScenarioSimulation.organization_id == organization_id)
        .options(selectinload(ScenarioSimulation.results))
        .order_by(ScenarioSimulation.created_at.desc())
    ).all()
    return [_scenario_to_response(r) for r in rows]


def get_scenario(db: Session, *, organization_id: str, scenario_id: str) -> ScenarioResponse:
    row = db.scalar(
        select(ScenarioSimulation)
        .where(
            ScenarioSimulation.id == scenario_id,
            ScenarioSimulation.organization_id == organization_id,
        )
        .options(selectinload(ScenarioSimulation.results))
    )
    if not row:
        raise NotFoundError("Scenario simulation not found")
    return _scenario_to_response(row)


def create_scenario(
    db: Session, *, organization_id: str, actor: User, payload: ScenarioCreate
) -> ScenarioResponse:
    scen = ScenarioSimulation(
        organization_id=organization_id,
        name=payload.name.strip(),
        scenario_type=payload.scenario_type,
        horizon_days=payload.horizon_days,
        demand_delta_pct=payload.demand_delta_pct,
        lead_time_delta_days=payload.lead_time_delta_days,
        supplier_capacity_pct=payload.supplier_capacity_pct,
        warehouse_capacity_pct=payload.warehouse_capacity_pct,
        inventory_shock_pct=payload.inventory_shock_pct,
        safety_stock_multiplier=payload.safety_stock_multiplier,
        procurement_cost_delta_pct=payload.procurement_cost_delta_pct,
        status="draft",
        notes=payload.notes,
        created_by_user_id=actor.id,
    )
    db.add(scen)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="sop.scenario.created",
        entity_type="scenario_simulation",
        entity_id=scen.id,
        details={"scenario_type": scen.scenario_type, "horizon_days": scen.horizon_days},
    )
    db.commit()
    if payload.auto_execute:
        return execute_scenario(db, organization_id=organization_id, actor=actor, scenario_id=scen.id)
    return get_scenario(db, organization_id=organization_id, scenario_id=scen.id)


def execute_scenario(
    db: Session, *, organization_id: str, actor: User, scenario_id: str
) -> ScenarioResponse:
    """Run deterministic S&OP projection connecting inventory, forecasts, suppliers, POs, and warehouses."""
    scen = db.scalar(
        select(ScenarioSimulation)
        .where(
            ScenarioSimulation.id == scenario_id,
            ScenarioSimulation.organization_id == organization_id,
        )
        .options(selectinload(ScenarioSimulation.results))
    )
    if not scen:
        raise NotFoundError("Scenario simulation not found")

    products = db.scalars(select(Product).where(Product.organization_id == organization_id)).all()
    inv_rows = db.scalars(
        select(InventoryItem).where(InventoryItem.organization_id == organization_id)
    ).all()
    warehouses = db.scalars(
        select(Warehouse).where(Warehouse.organization_id == organization_id)
    ).all()
    open_pos = db.scalars(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.status.in_(("pending_approval", "approved", "ordered", "partially_received")),
        )
        .options(selectinload(PurchaseOrder.items))
    ).all()
    forecasts = db.scalars(
        select(DemandForecastResult)
        .where(DemandForecastResult.organization_id == organization_id)
        .order_by(DemandForecastResult.created_at.desc())
        .limit(10)
    ).all()
    perf_rows = db.scalars(
        select(SupplierPerformanceRecord)
        .where(SupplierPerformanceRecord.organization_id == organization_id)
        .order_by(SupplierPerformanceRecord.created_at.desc())
        .limit(20)
    ).all()

    # Group inventory & forecast velocity by product
    prod_map = {p.id: p for p in products}
    inv_by_prod: dict[str, dict[str, float]] = {}
    for row in inv_rows:
        entry = inv_by_prod.setdefault(
            row.product_id, {"avail": 0.0, "safety": 0.0, "reorder": 0.0, "cost": float(row.unit_cost or 0)}
        )
        entry["avail"] += max(0, row.quantity_on_hand - row.quantity_reserved)
        entry["safety"] += max(0, row.safety_stock)
        entry["reorder"] += max(1, row.reorder_point)
        if row.unit_cost and float(row.unit_cost) > 0:
            entry["cost"] = float(row.unit_cost)

    forecast_daily_by_prod: dict[str, float] = {}
    for fc in forecasts:
        if not fc.product_id or fc.product_id in forecast_daily_by_prod:
            continue
        pts = json.loads(fc.forecast_points_json or "[]")
        if pts:
            avg_pt = sum(float(pt.get("predicted_quantity", 0)) for pt in pts) / len(pts)
            divisor = 1.0 if fc.granularity == "daily" else (7.0 if fc.granularity == "weekly" else 30.0)
            forecast_daily_by_prod[fc.product_id] = max(0.5, avg_pt / divisor)

    inbound_by_prod: dict[str, float] = {}
    cap_factor = max(0.0, scen.supplier_capacity_pct / 100.0)
    for po in open_pos:
        for item in po.items:
            if item.product_id:
                rem = max(0, item.quantity_ordered - item.quantity_received)
                inbound_by_prod[item.product_id] = inbound_by_prod.get(item.product_id, 0.0) + (
                    rem * cap_factor
                )

    sku_impacts: list[dict] = []
    total_base_daily = 0.0
    total_effective_avail = 0
    total_effective_safety = 0
    total_proc_units = 0
    weighted_cost = Decimal("0.00")

    product_ids_to_eval = sorted(set(inv_by_prod.keys()) | set(prod_map.keys()))
    for pid in product_ids_to_eval[:25]:
        prod = prod_map.get(pid)
        sku = prod.sku if prod else pid[:8]
        inv_stats = inv_by_prod.get(pid, {"avail": 0.0, "safety": 10.0, "reorder": 20.0, "cost": 0.0})
        unit_cost = float(prod.unit_cost) if (prod and prod.unit_cost) else inv_stats["cost"]
        if unit_cost <= 0:
            unit_cost = 25.0

        base_daily = forecast_daily_by_prod.get(pid, max(1.0, inv_stats["reorder"] / 15.0))
        proj_daily = max(0.1, base_daily * (1.0 + scen.demand_delta_pct / 100.0))
        proj_total = proj_daily * scen.horizon_days

        shock_mult = max(0.05, 1.0 + scen.inventory_shock_pct / 100.0)
        eff_avail = int(round(inv_stats["avail"] * shock_mult))
        eff_safety = int(round(inv_stats["safety"] * scen.safety_stock_multiplier))
        inbound = inbound_by_prod.get(pid, 0.0)

        runway = round(eff_avail / proj_daily, 2) if proj_daily > 0 else 999.0
        required_stock = proj_total + eff_safety + (proj_daily * max(0, scen.lead_time_delta_days))
        shortfall = max(0, int(math.ceil(required_stock - (eff_avail + inbound))))

        total_base_daily += base_daily
        total_effective_avail += eff_avail
        total_effective_safety += eff_safety
        total_proc_units += shortfall

        adj_unit_cost = Decimal(str(unit_cost)) * Decimal(str(1.0 + scen.procurement_cost_delta_pct / 100.0))
        weighted_cost += Decimal(shortfall) * adj_unit_cost

        sku_impacts.append(
            {
                "product_id": pid,
                "sku": sku,
                "available_units": eff_avail,
                "safety_stock_target": eff_safety,
                "projected_demand_units": int(round(proj_total)),
                "runway_days": runway,
                "shortfall_units": shortfall,
            }
        )

    if total_base_daily == 0.0:
        total_base_daily = 10.0

    proj_daily_all = max(0.1, total_base_daily * (1.0 + scen.demand_delta_pct / 100.0))
    proj_total_all = round(proj_daily_all * scen.horizon_days, 2)
    runway_all = round(total_effective_avail / proj_daily_all, 2) if proj_daily_all > 0 else 0.0

    # Warehouse capacity utilization
    total_cap = sum(w.total_capacity_units for w in warehouses) * max(0.1, scen.warehouse_capacity_pct / 100.0)
    total_occ = sum(w.occupied_units for w in warehouses) + total_proc_units * 0.25
    wh_util_pct = round(min(200.0, (total_occ / total_cap) * 100.0), 2) if total_cap > 0 else 0.0

    # Supplier disruption score combines capacity shortfall, lead-time delta, and historical delay
    avg_delay_hist = (
        sum(float(p.avg_delay_days or 0) for p in perf_rows) / len(perf_rows) if perf_rows else 0.0
    )
    disruption_score = round(
        min(
            100.0,
            max(0.0, (100.0 - scen.supplier_capacity_pct) * 0.8 + max(0, scen.lead_time_delta_days) * 2.5 + avg_delay_hist * 3.0),
        ),
        2,
    )

    # Stockout risk score
    coverage_ratio = (total_effective_avail / proj_total_all) if proj_total_all > 0 else 1.0
    risk_raw = max(0.0, min(100.0, (1.0 - min(1.0, coverage_ratio)) * 75.0 + disruption_score * 0.25))
    risk_score = round(risk_raw, 2)
    if risk_score >= 75:
        risk_tier = "critical"
    elif risk_score >= 50:
        risk_tier = "high"
    elif risk_score >= 25:
        risk_tier = "medium"
    else:
        risk_tier = "low"

    # Lead-time expediting surcharge (deterministic heuristic for planning comparison only)
    expedite_premium = Decimal(total_proc_units) * Decimal(str(max(0, scen.lead_time_delta_days) * 1.5))
    mitigation_cost = (weighted_cost + expedite_premium).quantize(Decimal("0.01"))

    recs: list[str] = []
    if total_proc_units > 0:
        recs.append(f"Schedule replenishment purchase orders for {total_proc_units} projected shortfall units.")
    if runway_all < scen.horizon_days:
        recs.append(f"Inventory runway ({runway_all}d) is shorter than {scen.horizon_days}d horizon; prioritize safety stock buffer.")
    if scen.supplier_capacity_pct < 85.0 or scen.lead_time_delta_days >= 7:
        recs.append("Split sourcing across qualified backup suppliers to mitigate lead-time and capacity shock.")
    if wh_util_pct >= 85.0:
        recs.append(f"Warehouse utilization projected at {wh_util_pct}%; pre-allocate inter-DC stock transfers.")
    if not recs:
        recs.append("Current stock and supplier capacity absorb the simulated shock within target bounds.")

    methodology = (
        "Deterministic scenario stress calculation built on organization inventory positions, latest DemandForecastResult series, "
        "open purchase orders, and warehouse capacities. Figures are scenario planning estimates, not guaranteed forecasts."
    )

    result = ScenarioSimulationResult(
        organization_id=organization_id,
        scenario_id=scen.id,
        executed_at=utc_now(),
        baseline_daily_demand=round(total_base_daily, 2),
        projected_daily_demand=round(proj_daily_all, 2),
        projected_total_demand=proj_total_all,
        available_inventory_units=total_effective_avail,
        effective_safety_stock_units=total_effective_safety,
        projected_inventory_runway_days=runway_all,
        stockout_risk_score=risk_score,
        stockout_risk_tier=risk_tier,
        recommended_procurement_units=total_proc_units,
        supplier_disruption_impact_score=disruption_score,
        projected_warehouse_utilization_pct=wh_util_pct,
        estimated_mitigation_cost=mitigation_cost,
        methodology_note=methodology,
        sku_impacts_json=json.dumps(sku_impacts[:15]),
        recommendations_json=json.dumps(recs),
    )
    db.add(result)
    scen.status = "executed"
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="sop.scenario.executed",
        entity_type="scenario_simulation",
        entity_id=scen.id,
        details={"risk_tier": risk_tier, "recommended_procurement_units": total_proc_units},
    )
    db.commit()
    return get_scenario(db, organization_id=organization_id, scenario_id=scen.id)


def compare_scenarios(
    db: Session, *, organization_id: str, scenario_ids: list[str]
) -> ScenarioComparisonResponse:
    rows = db.scalars(
        select(ScenarioSimulation)
        .where(
            ScenarioSimulation.organization_id == organization_id,
            ScenarioSimulation.id.in_(scenario_ids),
        )
        .options(selectinload(ScenarioSimulation.results))
    ).all()
    items: list[ScenarioComparisonItem] = []
    for r in rows:
        if not r.results:
            continue
        res = r.results[0]
        items.append(
            ScenarioComparisonItem(
                scenario_id=r.id,
                name=r.name,
                scenario_type=r.scenario_type,
                projected_total_demand=res.projected_total_demand,
                projected_inventory_runway_days=res.projected_inventory_runway_days,
                stockout_risk_tier=res.stockout_risk_tier,
                recommended_procurement_units=res.recommended_procurement_units,
                estimated_mitigation_cost=res.estimated_mitigation_cost,
                projected_warehouse_utilization_pct=res.projected_warehouse_utilization_pct,
            )
        )
    return ScenarioComparisonResponse(scenarios=items)


def delete_scenario(
    db: Session, *, organization_id: str, actor: User, scenario_id: str
) -> None:
    row = db.scalar(
        select(ScenarioSimulation).where(
            ScenarioSimulation.id == scenario_id,
            ScenarioSimulation.organization_id == organization_id,
        )
    )
    if not row:
        raise NotFoundError("Scenario simulation not found")
    if row.status == "archived":
        raise ValidationDomainError("Archived baseline scenarios cannot be deleted")
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="sop.scenario.deleted",
        entity_type="scenario_simulation",
        entity_id=row.id,
    )
    db.delete(row)
    db.commit()
