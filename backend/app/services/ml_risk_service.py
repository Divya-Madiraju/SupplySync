"""Explainable Supplier Performance & Supply Chain Risk Intelligence service."""

from __future__ import annotations

import json
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.auth import User
from app.models.coldchain import TemperatureExcursionAlert
from app.models.compliance import ComplianceViolation
from app.models.contract import ContractSLAMetric
from app.models.intelligence import RiskAssessmentRecord
from app.models.procurement import PurchaseOrder
from app.models.quality import CorrectiveActionRequest, QualityInspection
from app.models.shipment import Shipment
from app.models.supplier import Supplier, SupplierContract
from app.models.traceability import ProductRecall
from app.models.warehouse_inventory import InventoryItem, Warehouse
from app.schemas.intelligence import (
    RiskDimensionScore,
    SupplierRiskAssessmentResponse,
    SupplyChainRiskSummaryResponse,
)
from app.services.auth_service import record_audit_event


def _tier_from_score(score: float) -> str:
    if score >= 75.0:
        return "critical"
    if score >= 55.0:
        return "high"
    if score >= 30.0:
        return "medium"
    return "low"


def _compute_supplier_metrics(
    db: Session,
    *,
    organization_id: str,
    supplier_id: str | None = None,
) -> tuple[
    list[tuple[Supplier, list[RiskDimensionScore], float, list[str], str]],
    list[str],
    list[str],
    int,
    int,
]:
    sup_stmt = select(Supplier).where(Supplier.organization_id == organization_id)
    if supplier_id:
        sup_stmt = sup_stmt.where(Supplier.id == supplier_id)
    suppliers = list(db.scalars(sup_stmt).all())
    if supplier_id and not suppliers:
        raise NotFoundError("Supplier not found")

    all_pos = db.scalars(
        select(PurchaseOrder).where(PurchaseOrder.organization_id == organization_id)
    ).all()
    po_to_sup = {p.id: p.supplier_id for p in all_pos}
    total_org_spend = sum((Decimal(str(p.total_amount or 0)) for p in all_pos), Decimal("0.00"))

    shipments = db.scalars(
        select(Shipment).where(Shipment.organization_id == organization_id)
    ).all()
    inspections = db.scalars(
        select(QualityInspection).where(QualityInspection.organization_id == organization_id)
    ).all()
    capas = db.scalars(
        select(CorrectiveActionRequest).where(
            CorrectiveActionRequest.organization_id == organization_id
        )
    ).all()
    violations = db.scalars(
        select(ComplianceViolation).where(ComplianceViolation.organization_id == organization_id)
    ).all()
    contracts = db.scalars(
        select(SupplierContract).where(SupplierContract.organization_id == organization_id)
    ).all()
    contract_to_sup = {c.id: c.supplier_id for c in contracts}
    sla_metrics = db.scalars(
        select(ContractSLAMetric).where(ContractSLAMetric.organization_id == organization_id)
    ).all()

    warehouses = db.scalars(
        select(Warehouse).where(Warehouse.organization_id == organization_id)
    ).all()
    inv_items = db.scalars(
        select(InventoryItem).where(InventoryItem.organization_id == organization_id)
    ).all()
    open_excursions = db.scalars(
        select(TemperatureExcursionAlert).where(
            TemperatureExcursionAlert.organization_id == organization_id,
            TemperatureExcursionAlert.status == "open",
        )
    ).all()
    active_recalls = db.scalars(
        select(ProductRecall).where(
            ProductRecall.organization_id == organization_id,
            ProductRecall.status != "closed",
        )
    ).all()

    wh_bottlenecks: list[str] = []
    max_wh_util = 0.0
    for w in warehouses:
        tot = float(w.total_capacity_units or 0)
        occ = float(w.occupied_units or 0)
        util = (occ / tot * 100.0) if tot > 0 else 0.0
        max_wh_util = max(max_wh_util, util)
        if util >= 80.0:
            wh_bottlenecks.append(f"{w.code} ({w.name}) at {util:.1f}% capacity")

    low_stock_skus = sum(
        1
        for i in inv_items
        if float(i.quantity_on_hand or 0) <= float(i.reorder_point or 0)
    )
    open_disruptions = len(open_excursions) + len(active_recalls)
    capacity_stress_score = min(
        100.0,
        max_wh_util * 0.6 + min(low_stock_skus * 8.0, 25.0) + min(open_disruptions * 10.0, 25.0),
    )

    concentration_alerts: list[str] = []
    results: list[tuple[Supplier, list[RiskDimensionScore], float, list[str], str]] = []

    for s in suppliers:
        s_pos = [p for p in all_pos if p.supplier_id == s.id]
        s_spend = sum((Decimal(str(p.total_amount or 0)) for p in s_pos), Decimal("0.00"))
        spend_share = float(s_spend / total_org_spend) * 100.0 if total_org_spend > 0 else 0.0

        s_ships = [sh for sh in shipments if sh.purchase_order_id and po_to_sup.get(sh.purchase_order_id) == s.id]
        delayed_ships = sum(
            1
            for sh in s_ships
            if sh.status == "delayed"
            or (sh.actual_delivery_at and sh.expected_delivery_at and sh.actual_delivery_at > sh.expected_delivery_at)
        )
        delay_rate = (delayed_ships / len(s_ships)) * 100.0 if s_ships else 0.0
        delivery_risk = min(100.0, delay_rate * 1.4 + (15.0 if s.risk_level in ("high", "critical") else 0.0))

        s_insp = [qi for qi in inspections if qi.supplier_id == s.id]
        insp_units = sum(int(qi.inspected_quantity or 0) for qi in s_insp)
        rej_units = sum(int(qi.rejected_quantity or 0) for qi in s_insp)
        defect_rate = (rej_units / insp_units) * 100.0 if insp_units > 0 else 0.0
        s_open_capas = sum(1 for c in capas if c.supplier_id == s.id and c.status not in ("closed", "verified"))
        quality_risk = min(100.0, defect_rate * 2.5 + s_open_capas * 18.0)

        s_open_viol = sum(1 for v in violations if v.supplier_id == s.id and v.status != "resolved")
        s_slas = [m for m in sla_metrics if contract_to_sup.get(m.contract_id) == s.id]
        sla_breach_rate = (
            (sum(1 for m in s_slas if m.is_breach) / len(s_slas)) * 100.0 if s_slas else 0.0
        )
        comp_penalty = 20.0 if s.compliance_status != "verified" else 0.0
        compliance_risk = min(100.0, s_open_viol * 28.0 + sla_breach_rate * 0.8 + comp_penalty)

        concentration_risk = min(100.0, spend_share * 1.15)
        if spend_share >= 50.0 and len(suppliers) >= 1:
            concentration_alerts.append(
                f"{s.name} holds {spend_share:.1f}% of procurement spend (single-source exposure)"
            )

        dimensions = [
            RiskDimensionScore(
                dimension="delivery_delay_risk",
                score=round(delivery_risk, 2),
                weight=0.30,
                rationale=f"{delayed_ships}/{len(s_ships)} delayed shipments ({delay_rate:.1f}% delay rate).",
            ),
            RiskDimensionScore(
                dimension="quality_defect_risk",
                score=round(quality_risk, 2),
                weight=0.25,
                rationale=f"{defect_rate:.1f}% inspected defect rate with {s_open_capas} open CAPA request(s).",
            ),
            RiskDimensionScore(
                dimension="compliance_sla_risk",
                score=round(compliance_risk, 2),
                weight=0.20,
                rationale=f"{s_open_viol} open compliance violation(s), {sla_breach_rate:.1f}% SLA breach rate, status '{s.compliance_status}'.",
            ),
            RiskDimensionScore(
                dimension="procurement_concentration_risk",
                score=round(concentration_risk, 2),
                weight=0.15,
                rationale=f"Supplier represents {spend_share:.1f}% of organization PO expenditure.",
            ),
            RiskDimensionScore(
                dimension="warehouse_capacity_stress",
                score=round(capacity_stress_score, 2),
                weight=0.10,
                rationale=f"Peak warehouse utilization {max_wh_util:.1f}%, {low_stock_skus} low-stock SKUs, {open_disruptions} active disruption alert(s).",
            ),
        ]

        overall = round(sum(d.score * d.weight for d in dimensions), 2)
        mitigations: list[str] = []
        if delivery_risk >= 45.0:
            mitigations.append(f"Qualify backup lane or regional buffer carrier for {s.name} shipments.")
        if quality_risk >= 40.0:
            mitigations.append(f"Enforce lot-level incoming inspection & close {s_open_capas} CAPA action(s) for {s.name}.")
        if compliance_risk >= 40.0:
            mitigations.append(f"Schedule immediate compliance remediation audit and verify certifications for {s.name}.")
        if spend_share >= 45.0:
            mitigations.append(f"Dual-source spend away from {s.name} ({spend_share:.1f}% spend share) to cut dependency risk.")
        if not mitigations:
            mitigations.append(f"Maintain standard quarterly QBR monitoring for {s.name}.")

        summary = (
            f"{s.name} scored {overall:.1f}/100 ({_tier_from_score(overall)} risk): "
            f"delivery={delivery_risk:.1f}, quality={quality_risk:.1f}, compliance={compliance_risk:.1f}."
        )
        results.append((s, dimensions, overall, mitigations, summary))

    results.sort(key=lambda item: item[2], reverse=True)
    return results, concentration_alerts, wh_bottlenecks, low_stock_skus, open_disruptions


def run_supplier_risk_assessment(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    supplier_id: str | None = None,
) -> list[SupplierRiskAssessmentResponse]:
    """Evaluate and persist explainable supplier risk assessments."""
    results, _, _, _, _ = _compute_supplier_metrics(
        db, organization_id=organization_id, supplier_id=supplier_id
    )
    out: list[SupplierRiskAssessmentResponse] = []
    for s, dims, overall, mitigations, summary in results:
        tier = _tier_from_score(overall)
        row = RiskAssessmentRecord(
            organization_id=organization_id,
            scope="supplier",
            supplier_id=s.id,
            overall_risk_score=overall,
            risk_tier=tier,
            dimensions_json=json.dumps([d.model_dump() for d in dims]),
            mitigations_json=json.dumps(mitigations),
            vulnerability_summary=summary,
            created_by_user_id=actor.id,
        )
        db.add(row)
        db.flush()
        record_audit_event(
            db,
            organization_id=organization_id,
            actor_user_id=actor.id,
            action="intelligence.supplier_risk.evaluate",
            entity_type="risk_assessment_record",
            entity_id=row.id,
        )
        out.append(_to_response(row, s.name))
    db.commit()
    return out


def list_supplier_risk_assessments(
    db: Session, *, organization_id: str
) -> list[SupplierRiskAssessmentResponse]:
    rows = db.scalars(
        select(RiskAssessmentRecord)
        .where(RiskAssessmentRecord.organization_id == organization_id)
        .order_by(RiskAssessmentRecord.created_at.desc())
        .limit(50)
    ).all()
    sup_names = {
        s.id: s.name
        for s in db.scalars(
            select(Supplier).where(Supplier.organization_id == organization_id)
        ).all()
    }
    return [_to_response(r, sup_names.get(r.supplier_id or "")) for r in rows]


def get_supply_chain_vulnerability_summary(
    db: Session, *, organization_id: str
) -> SupplyChainRiskSummaryResponse:
    """Compute holistic real-time supply chain risk & vulnerability intelligence without mutating DB."""
    results, conc_alerts, wh_bottlenecks, low_stock_skus, open_disruptions = _compute_supplier_metrics(
        db, organization_id=organization_id
    )
    assessments: list[SupplierRiskAssessmentResponse] = []
    all_mitigations: list[str] = []
    for s, dims, overall, mitigations, summary in results:
        assessments.append(
            SupplierRiskAssessmentResponse(
                id=f"live-{s.id}",
                organization_id=organization_id,
                scope="supplier",
                supplier_id=s.id,
                supplier_name=s.name,
                overall_risk_score=overall,
                risk_tier=_tier_from_score(overall),
                dimensions=dims,
                mitigations=mitigations,
                vulnerability_summary=summary,
                created_at=s.updated_at or s.created_at,
            )
        )
        for m in mitigations:
            if m not in all_mitigations:
                all_mitigations.append(m)

    avg_score = round(sum(a.overall_risk_score for a in assessments) / len(assessments), 2) if assessments else 0.0
    high_risk = sum(1 for a in assessments if a.risk_tier in ("high", "critical"))
    if wh_bottlenecks:
        all_mitigations.append("Rebalance inventory allocation from constrained high-utilization warehouses.")
    if low_stock_skus > 0:
        all_mitigations.append(f"Trigger replenishment review for {low_stock_skus} SKU position(s) at or below reorder point.")

    return SupplyChainRiskSummaryResponse(
        overall_network_risk_score=avg_score,
        network_risk_tier=_tier_from_score(avg_score),
        high_risk_supplier_count=high_risk,
        single_source_dependency_alerts=conc_alerts,
        warehouse_capacity_bottlenecks=wh_bottlenecks,
        inventory_shortage_risk_skus=low_stock_skus,
        open_disruption_signals=open_disruptions,
        prioritized_mitigations=all_mitigations[:10],
        supplier_assessments=assessments,
    )


def _to_response(row: RiskAssessmentRecord, supplier_name: str | None) -> SupplierRiskAssessmentResponse:
    return SupplierRiskAssessmentResponse(
        id=row.id,
        organization_id=row.organization_id,
        scope=row.scope,
        supplier_id=row.supplier_id,
        supplier_name=supplier_name,
        overall_risk_score=row.overall_risk_score,
        risk_tier=row.risk_tier,
        dimensions=[RiskDimensionScore(**d) for d in json.loads(row.dimensions_json)],
        mitigations=json.loads(row.mitigations_json),
        vulnerability_summary=row.vulnerability_summary,
        created_at=row.created_at,
    )
