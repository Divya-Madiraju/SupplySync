"""Explainable Anomaly & Fraud Detection engine across procurement, invoices, inventory, freight, and shipments."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.auth import User
from app.models.freight import FreightInvoice, TransportationExpense
from app.models.intelligence import AnomalyDetectionAlert
from app.models.procurement import PurchaseInvoice, PurchaseOrder
from app.models.shipment import Shipment
from app.models.warehouse_inventory import StockMovement
from app.schemas.intelligence import (
    AnomalyAlertResponse,
    AnomalyAlertUpdate,
    AnomalyScanResponse,
)
from app.services.auth_service import record_audit_event
from app.services.ml_runtime import score_isolation_forest_outliers


def run_anomaly_detection_scan(
    db: Session,
    *,
    organization_id: str,
    actor: User,
) -> AnomalyScanResponse:
    """Scan operational & financial entities for duplicates, variance fraud, and multivariate outliers."""
    existing = db.scalars(
        select(AnomalyDetectionAlert).where(
            AnomalyDetectionAlert.organization_id == organization_id,
            AnomalyDetectionAlert.status.in_(("open", "investigating")),
        )
    ).all()
    existing_keys = {(a.entity_type, a.entity_id, a.anomaly_type) for a in existing}

    candidates: list[dict[str, Any]] = []
    runtime_used = "rule+z_score"

    # 1. Duplicate Purchase Orders & PO spend outliers
    pos = list(
        db.scalars(select(PurchaseOrder).where(PurchaseOrder.organization_id == organization_id)).all()
    )
    po_sig: dict[tuple[str, str, str], list[PurchaseOrder]] = {}
    for po in pos:
        key = (po.supplier_id, str(po.order_date), f"{float(po.total_amount or 0):.2f}")
        po_sig.setdefault(key, []).append(po)
    for _, group in po_sig.items():
        if len(group) > 1:
            for dup in group[1:]:
                candidates.append(
                    {
                        "domain": "procurement",
                        "entity_type": "purchase_order",
                        "entity_id": dup.id,
                        "anomaly_type": "duplicate_po",
                        "severity": "high",
                        "anomaly_score": 0.92,
                        "detection_method": "rule_duplicate",
                        "explanation": (
                            f"PO {dup.po_number} matches {group[0].po_number} in supplier, order date, and total (${float(dup.total_amount):.2f})."
                        ),
                        "evidence": {
                            "po_number": dup.po_number,
                            "matching_po": group[0].po_number,
                            "amount": float(dup.total_amount or 0),
                        },
                    }
                )

    if len(pos) >= 3:
        po_amts = np.asarray([[float(p.total_amount or 0)] for p in pos], dtype=float)
        scores, backend_lbl = score_isolation_forest_outliers(po_amts, contamination=0.2)
        runtime_used = backend_lbl
        med_po = float(np.median(po_amts))
        for po, sc in zip(pos, scores):
            val = float(po.total_amount or 0)
            if sc >= 0.72 and val > med_po * 2.0:
                candidates.append(
                    {
                        "domain": "procurement",
                        "entity_type": "purchase_order",
                        "entity_id": po.id,
                        "anomaly_type": "multivariate_outlier",
                        "severity": "high" if sc >= 0.85 else "medium",
                        "anomaly_score": float(sc),
                        "detection_method": "isolation_forest",
                        "explanation": (
                            f"PO {po.po_number} value (${val:,.2f}) is an abnormal outlier vs median PO spend (${med_po:,.2f})."
                        ),
                        "evidence": {"po_number": po.po_number, "amount": val, "median": med_po},
                    }
                )

    # 2. Purchase Invoice variance against matched PO
    po_map = {p.id: p for p in pos}
    pinvs = db.scalars(
        select(PurchaseInvoice).where(PurchaseInvoice.organization_id == organization_id)
    ).all()
    for inv in pinvs:
        po = po_map.get(inv.purchase_order_id)
        if not po:
            continue
        po_tot = float(po.total_amount or 0)
        inv_amt = float(inv.amount or 0)
        if po_tot > 0:
            var_pct = ((inv_amt - po_tot) / po_tot) * 100.0
            if var_pct >= 20.0:
                candidates.append(
                    {
                        "domain": "invoice",
                        "entity_type": "purchase_invoice",
                        "entity_id": inv.id,
                        "anomaly_type": "invoice_variance",
                        "severity": "critical" if var_pct >= 40.0 else "high",
                        "anomaly_score": min(0.99, round(0.65 + var_pct / 200.0, 4)),
                        "detection_method": "z_score",
                        "explanation": (
                            f"Invoice {inv.invoice_number} (${inv_amt:,.2f}) exceeds matched PO {po.po_number} (${po_tot:,.2f}) by {var_pct:.1f}%."
                        ),
                        "evidence": {"invoice_number": inv.invoice_number, "po_number": po.po_number, "variance_pct": round(var_pct, 2)},
                    }
                )

    # 3. Suspicious inventory adjustment drops
    movements = db.scalars(
        select(StockMovement).where(StockMovement.organization_id == organization_id)
    ).all()
    adj_drops = [
        m
        for m in movements
        if m.movement_type in ("adjustment", "reconciliation") and float(m.quantity_delta or 0) < 0
    ]
    if adj_drops:
        drops = np.asarray([abs(float(m.quantity_delta)) for m in adj_drops], dtype=float)
        med_d = float(np.median(drops))
        std_d = float(np.std(drops)) if len(drops) > 1 else 0.0
        for m in adj_drops:
            qty = abs(float(m.quantity_delta))
            z = ((qty - med_d) / std_d) if std_d > 1e-6 else (3.0 if qty >= 50 else 0.0)
            if z >= 1.8 or qty >= 100:
                candidates.append(
                    {
                        "domain": "inventory",
                        "entity_type": "stock_movement",
                        "entity_id": m.id,
                        "anomaly_type": "stock_discrepancy",
                        "severity": "high" if qty >= 100 else "medium",
                        "anomaly_score": min(0.98, round(0.65 + min(z, 5.0) * 0.06, 4)),
                        "detection_method": "z_score",
                        "explanation": (
                            f"Suspicious negative {m.movement_type} adjustment of -{qty:.0f} units recorded in warehouse {m.warehouse_id}."
                        ),
                        "evidence": {"warehouse_id": m.warehouse_id, "product_id": m.product_id, "delta": -qty},
                    }
                )

    # 4. Duplicate Shipments & Abnormal Freight Expenses
    shipments = list(
        db.scalars(select(Shipment).where(Shipment.organization_id == organization_id)).all()
    )
    ship_sig: dict[tuple[str, str, str, str], list[Shipment]] = {}
    for s in shipments:
        day_str = s.created_at.date().isoformat() if s.created_at else ""
        k = (s.origin_name.lower(), s.destination_name.lower(), (s.carrier_name or "").lower(), day_str)
        ship_sig.setdefault(k, []).append(s)
    for _, grp in ship_sig.items():
        if len(grp) > 1:
            for dup_s in grp[1:]:
                candidates.append(
                    {
                        "domain": "shipment",
                        "entity_type": "shipment",
                        "entity_id": dup_s.id,
                        "anomaly_type": "duplicate_shipment",
                        "severity": "medium",
                        "anomaly_score": 0.84,
                        "detection_method": "rule_duplicate",
                        "explanation": (
                            f"Shipment {dup_s.shipment_number} duplicates lane/carrier of {grp[0].shipment_number} on the same day."
                        ),
                        "evidence": {"shipment_number": dup_s.shipment_number, "matching_shipment": grp[0].shipment_number},
                    }
                )

    expenses = list(
        db.scalars(
            select(TransportationExpense).where(
                TransportationExpense.organization_id == organization_id
            )
        ).all()
    )
    if len(expenses) >= 3:
        exp_mat = np.asarray(
            [[float(e.amount or 0), float(e.distance_km or 100.0)] for e in expenses],
            dtype=float,
        )
        e_scores, e_backend = score_isolation_forest_outliers(exp_mat, contamination=0.2)
        runtime_used = e_backend
        med_e = float(np.median(exp_mat[:, 0]))
        for e, sc in zip(expenses, e_scores):
            amt = float(e.amount or 0)
            if sc >= 0.72 and amt > med_e * 1.8:
                candidates.append(
                    {
                        "domain": "freight",
                        "entity_type": "transportation_expense",
                        "entity_id": e.id,
                        "anomaly_type": "abnormal_freight_expense",
                        "severity": "high" if sc >= 0.85 else "medium",
                        "anomaly_score": float(sc),
                        "detection_method": "isolation_forest",
                        "explanation": (
                            f"Transportation expense ({e.expense_type}) of ${amt:,.2f} flagged as multivariate outlier vs median ${med_e:,.2f}."
                        ),
                        "evidence": {"expense_type": e.expense_type, "amount": amt, "median_amount": med_e},
                    }
                )

    finvs = db.scalars(
        select(FreightInvoice).where(FreightInvoice.organization_id == organization_id)
    ).all()
    for fi in finvs:
        est = float(fi.estimated_amount or 0)
        bil = float(fi.billed_amount or 0)
        if est > 0 and ((bil - est) / est) >= 0.25:
            var_p = ((bil - est) / est) * 100.0
            candidates.append(
                {
                    "domain": "freight",
                    "entity_type": "freight_invoice",
                    "entity_id": fi.id,
                    "anomaly_type": "invoice_variance",
                    "severity": "high",
                    "anomaly_score": min(0.96, round(0.70 + var_p / 200.0, 4)),
                    "detection_method": "z_score",
                    "explanation": (
                        f"Freight invoice {fi.invoice_number} billed ${bil:,.2f} vs estimated ${est:,.2f} (+{var_p:.1f}%)."
                    ),
                    "evidence": {"invoice_number": fi.invoice_number, "billed": bil, "estimated": est},
                }
            )

    created_alerts: list[AnomalyDetectionAlert] = []
    for cand in candidates:
        dedup_key = (cand["entity_type"], cand["entity_id"], cand["anomaly_type"])
        if dedup_key in existing_keys:
            continue
        existing_keys.add(dedup_key)
        row = AnomalyDetectionAlert(
            organization_id=organization_id,
            domain=cand["domain"],
            entity_type=cand["entity_type"],
            entity_id=cand["entity_id"],
            anomaly_type=cand["anomaly_type"],
            severity=cand["severity"],
            anomaly_score=cand["anomaly_score"],
            detection_method=cand["detection_method"],
            explanation=cand["explanation"],
            evidence_json=json.dumps(cand["evidence"]),
            status="open",
        )
        db.add(row)
        db.flush()
        created_alerts.append(row)

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="intelligence.anomaly_scan.run",
        entity_type="anomaly_detection_alert",
        entity_id=created_alerts[0].id if created_alerts else organization_id,
    )
    db.commit()

    all_rows = db.scalars(
        select(AnomalyDetectionAlert)
        .where(AnomalyDetectionAlert.organization_id == organization_id)
        .order_by(AnomalyDetectionAlert.detected_at.desc())
        .limit(100)
    ).all()
    open_cnt = sum(1 for r in all_rows if r.status in ("open", "investigating"))

    return AnomalyScanResponse(
        newly_detected_count=len(created_alerts),
        total_open_alerts=open_cnt,
        runtime_backend=runtime_used,
        alerts=[_to_response(r) for r in all_rows],
    )


def list_anomaly_alerts(
    db: Session,
    *,
    organization_id: str,
    status: str | None = None,
    domain: str | None = None,
) -> list[AnomalyAlertResponse]:
    stmt = select(AnomalyDetectionAlert).where(
        AnomalyDetectionAlert.organization_id == organization_id
    )
    if status:
        stmt = stmt.where(AnomalyDetectionAlert.status == status)
    if domain:
        stmt = stmt.where(AnomalyDetectionAlert.domain == domain)
    rows = db.scalars(stmt.order_by(AnomalyDetectionAlert.detected_at.desc()).limit(100)).all()
    return [_to_response(r) for r in rows]


def update_anomaly_investigation(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    alert_id: str,
    payload: AnomalyAlertUpdate,
) -> AnomalyAlertResponse:
    row = db.scalar(
        select(AnomalyDetectionAlert).where(
            AnomalyDetectionAlert.id == alert_id,
            AnomalyDetectionAlert.organization_id == organization_id,
        )
    )
    if not row:
        raise NotFoundError("Anomaly alert not found")

    row.status = payload.status
    if payload.investigation_notes is not None:
        row.investigation_notes = payload.investigation_notes
    if payload.status in ("resolved", "dismissed"):
        row.resolved_by_user_id = actor.id
        row.resolved_at = datetime.now(timezone.utc)

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="intelligence.anomaly_alert.updated",
        entity_type="anomaly_detection_alert",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _to_response(row)


def _to_response(row: AnomalyDetectionAlert) -> AnomalyAlertResponse:
    return AnomalyAlertResponse(
        id=row.id,
        organization_id=row.organization_id,
        domain=row.domain,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        anomaly_type=row.anomaly_type,
        severity=row.severity,
        anomaly_score=row.anomaly_score,
        detection_method=row.detection_method,
        explanation=row.explanation,
        evidence=json.loads(row.evidence_json),
        status=row.status,
        investigation_notes=row.investigation_notes,
        detected_at=row.detected_at,
        resolved_at=row.resolved_at,
    )
