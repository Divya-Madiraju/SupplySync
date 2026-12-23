"""Carbon Footprint & Supply Chain Sustainability Intelligence service."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.fleet import FuelRecord
from app.models.freight import TransportationExpense
from app.models.intelligence import SustainabilityReportRecord
from app.models.procurement import PurchaseOrder
from app.models.quality import QualityInspection
from app.models.route import Route
from app.models.shipment import Shipment
from app.models.supplier import Supplier
from app.models.warehouse_inventory import Warehouse
from app.schemas.intelligence import (
    RouteEmissionMetric,
    SustainabilityEvaluateRequest,
    SustainabilityReportResponse,
    SustainableSupplierMetric,
    WarehouseEmissionMetric,
)
from app.services.auth_service import record_audit_event

_DIESEL_KG_PER_LITER = 2.68
_ROAD_FREIGHT_KG_PER_TONNE_KM = 0.062
_GRID_ELECTRICITY_KG_PER_KWH = 0.386
_ROAD_VEHICLE_KG_PER_KM = 0.82


def evaluate_sustainability_footprint(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: SustainabilityEvaluateRequest,
) -> SustainabilityReportResponse:
    """Estimate Scope 1/2/3 logistics & warehouse GHG emissions using documented DEFRA/EPA factors."""
    fuel_records = list(
        db.scalars(select(FuelRecord).where(FuelRecord.organization_id == organization_id)).all()
    )
    expenses = list(
        db.scalars(
            select(TransportationExpense).where(
                TransportationExpense.organization_id == organization_id
            )
        ).all()
    )
    routes = list(
        db.scalars(select(Route).where(Route.organization_id == organization_id)).all()
    )
    warehouses = list(
        db.scalars(select(Warehouse).where(Warehouse.organization_id == organization_id)).all()
    )
    suppliers = list(
        db.scalars(select(Supplier).where(Supplier.organization_id == organization_id)).all()
    )
    pos = list(
        db.scalars(select(PurchaseOrder).where(PurchaseOrder.organization_id == organization_id)).all()
    )
    shipments = list(
        db.scalars(select(Shipment).where(Shipment.organization_id == organization_id)).all()
    )
    inspections = list(
        db.scalars(
            select(QualityInspection).where(QualityInspection.organization_id == organization_id)
        ).all()
    )

    # 1. Transportation CO2e & fuel efficiency
    total_liters = sum(float(f.liters or 0) for f in fuel_records)
    eff_samples = [
        float(f.efficiency_km_per_liter)
        for f in fuel_records
        if f.efficiency_km_per_liter is not None and float(f.efficiency_km_per_liter) > 0
    ]
    avg_eff = round(sum(eff_samples) / len(eff_samples), 2) if eff_samples else 3.4

    fuel_co2e = total_liters * _DIESEL_KG_PER_LITER

    route_metrics: list[RouteEmissionMetric] = []
    route_co2e_sum = 0.0
    for r in routes:
        dist = float(r.total_distance_km or 0)
        est_kg = round(dist * _ROAD_VEHICLE_KG_PER_KM, 2)
        savings = 0.0 if r.is_optimized else round(est_kg * 0.12, 2)
        route_co2e_sum += est_kg
        route_metrics.append(
            RouteEmissionMetric(
                route_id=r.id,
                route_code=r.route_code,
                route_name=r.name,
                distance_km=round(dist, 2),
                estimated_co2e_kg=est_kg,
                is_optimized=bool(r.is_optimized),
                potential_savings_kg=savings,
            )
        )

    expense_dist = sum(float(e.distance_km or 0) for e in expenses)
    expense_co2e = expense_dist * _ROAD_VEHICLE_KG_PER_KM

    # Use fuel-based CO2e when recorded, supplemented by route/shipment activity estimates
    shipment_tonnes = sum(max(float(s.total_weight_kg or 500.0) / 1000.0, 0.2) for s in shipments)
    shipment_est_co2e = shipment_tonnes * 450.0 * _ROAD_FREIGHT_KG_PER_TONNE_KM
    transport_co2e = round(max(fuel_co2e + expense_co2e, route_co2e_sum + shipment_est_co2e), 2)

    # 2. Warehouse energy & Scope 2 grid emissions
    imported_map = {w.warehouse_id: w.imported_kwh for w in payload.warehouse_energy_imports}
    wh_metrics: list[WarehouseEmissionMetric] = []
    wh_co2e_sum = 0.0
    for wh in warehouses:
        if wh.id in imported_map:
            kwh = round(float(imported_map[wh.id]), 2)
            source_lbl = "imported_meter_kwh"
        else:
            # Estimated facility load from occupied inventory capacity & cold-chain multiplier
            occ = max(float(wh.occupied_units or 0), float(wh.total_capacity_units or 1000) * 0.15)
            mult = 1.35 if wh.supports_cold_chain else 1.0
            kwh = round(occ * 0.85 * mult, 2)
            source_lbl = "estimated_capacity_intensity"
        wh_kg = round(kwh * _GRID_ELECTRICITY_KG_PER_KWH, 2)
        wh_co2e_sum += wh_kg
        wh_metrics.append(
            WarehouseEmissionMetric(
                warehouse_id=wh.id,
                warehouse_code=wh.code,
                warehouse_name=wh.name,
                energy_kwh=kwh,
                data_source=source_lbl,
                estimated_co2e_kg=wh_kg,
            )
        )

    wh_co2e_sum = round(wh_co2e_sum, 2)
    total_co2e = round(transport_co2e + wh_co2e_sum, 2)

    # 3. Sustainable supplier scoring
    po_to_sup = {p.id: p.supplier_id for p in pos}
    sup_scores: list[SustainableSupplierMetric] = []
    for s in suppliers:
        s_ships = [sh for sh in shipments if sh.purchase_order_id and po_to_sup.get(sh.purchase_order_id) == s.id]
        s_tonnes = sum(max(float(sh.total_weight_kg or 500.0) / 1000.0, 0.2) for sh in s_ships)
        est_s_co2e = round(s_tonnes * 450.0 * _ROAD_FREIGHT_KG_PER_TONNE_KM, 2)

        s_insp = [qi for qi in inspections if qi.supplier_id == s.id]
        tot_i = sum(int(qi.inspected_quantity or 0) for qi in s_insp)
        tot_r = sum(int(qi.rejected_quantity or 0) for qi in s_insp)
        scrap_rate = (tot_r / tot_i) if tot_i > 0 else 0.0

        comp_bonus = 25.0 if s.compliance_status == "verified" else 10.0
        waste_score = max(0.0, 45.0 * (1.0 - scrap_rate * 2.0))
        transit_score = max(5.0, 30.0 - min(25.0, est_s_co2e / 120.0))
        green_score = round(min(100.0, comp_bonus + waste_score + transit_score), 2)
        tier = "A" if green_score >= 80 else "B" if green_score >= 60 else "C"
        sup_scores.append(
            SustainableSupplierMetric(
                supplier_id=s.id,
                supplier_name=s.name,
                compliance_status=s.compliance_status,
                sustainability_score=green_score,
                estimated_shipment_co2e_kg=est_s_co2e,
                rating_tier=tier,
            )
        )
    sup_scores.sort(key=lambda r: r.sustainability_score, reverse=True)

    methodology = (
        "Estimated GHG emissions calculated per GHG Protocol & DEFRA/EPA conversion factors: "
        f"{_DIESEL_KG_PER_LITER} kg CO2e/L diesel fuel, {_ROAD_VEHICLE_KG_PER_KM} kg CO2e/km road route distance, "
        f"{_ROAD_FREIGHT_KG_PER_TONNE_KM} kg CO2e/tonne-km cargo activity, and {_GRID_ELECTRICITY_KG_PER_KWH} kg CO2e/kWh "
        "grid electricity (using imported kWh where supplied and capacity-based estimation otherwise)."
    )
    factors = {
        "diesel_kg_co2e_per_liter": _DIESEL_KG_PER_LITER,
        "road_freight_kg_co2e_per_tonne_km": _ROAD_FREIGHT_KG_PER_TONNE_KM,
        "road_vehicle_kg_co2e_per_km": _ROAD_VEHICLE_KG_PER_KM,
        "grid_electricity_kg_co2e_per_kwh": _GRID_ELECTRICITY_KG_PER_KWH,
    }

    details = {
        "emission_factors_used": factors,
        "route_comparisons": [r.model_dump() for r in route_metrics],
        "warehouse_emissions": [w.model_dump() for w in wh_metrics],
        "supplier_scores": [s.model_dump() for s in sup_scores],
    }

    row = SustainabilityReportRecord(
        organization_id=organization_id,
        report_name=payload.report_name,
        transport_co2e_kg=transport_co2e,
        warehouse_co2e_kg=wh_co2e_sum,
        total_co2e_kg=total_co2e,
        avg_fuel_efficiency_km_per_l=avg_eff,
        methodology_disclosure=methodology,
        details_json=json.dumps(details),
        created_by_user_id=actor.id,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="intelligence.sustainability.evaluate",
        entity_type="sustainability_report_record",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _to_response(row)


def _to_response(row: SustainabilityReportRecord) -> SustainabilityReportResponse:
    det = json.loads(row.details_json)
    return SustainabilityReportResponse(
        id=row.id,
        organization_id=row.organization_id,
        report_name=row.report_name,
        transport_co2e_kg=row.transport_co2e_kg,
        warehouse_co2e_kg=row.warehouse_co2e_kg,
        total_co2e_kg=row.total_co2e_kg,
        avg_fuel_efficiency_km_per_l=row.avg_fuel_efficiency_km_per_l,
        emission_factors_used=det.get("emission_factors_used", {}),
        methodology_disclosure=row.methodology_disclosure,
        route_comparisons=[RouteEmissionMetric(**r) for r in det.get("route_comparisons", [])],
        warehouse_emissions=[WarehouseEmissionMetric(**w) for w in det.get("warehouse_emissions", [])],
        supplier_scores=[SustainableSupplierMetric(**s) for s in det.get("supplier_scores", [])],
        created_at=row.created_at,
    )


def list_sustainability_reports(
    db: Session, *, organization_id: str
) -> list[SustainabilityReportResponse]:
    rows = db.scalars(
        select(SustainabilityReportRecord)
        .where(SustainabilityReportRecord.organization_id == organization_id)
        .order_by(SustainabilityReportRecord.created_at.desc())
        .limit(50)
    ).all()
    return [_to_response(r) for r in rows]
