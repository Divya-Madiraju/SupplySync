"""ML Shipment Delay Prediction service with validation metrics & factor explainability."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.auth import User
from app.models.intelligence import DelayPredictionRecord
from app.models.shipment import Shipment, ShipmentException
from app.schemas.intelligence import (
    DelayContributingFactor,
    DelayPredictionRequest,
    DelayPredictionResponse,
)
from app.services.auth_service import record_audit_event
from app.services.ml_runtime import compute_binary_classification_metrics, fit_delay_classifier

_PRIORITY_RISK = {"urgent": 1.0, "high": 0.75, "normal": 0.45, "low": 0.25}
_FEATURE_NAMES = [
    "distance_km",
    "weight_kg",
    "priority_urgency",
    "carrier_delay_rate",
    "exception_count",
]


def _build_training_dataset(
    seed_key: str,
    shipments: list[Shipment],
    exception_counts: dict[str, int],
) -> tuple[np.ndarray, np.ndarray, bool, int]:
    """Assemble historical labeled shipments plus synthetic calibration samples when scarce."""
    rows: list[list[float]] = []
    labels: list[int] = []

    carrier_totals: dict[str, int] = {}
    carrier_delays: dict[str, int] = {}
    for s in shipments:
        c = s.carrier_name or "Unknown"
        carrier_totals[c] = carrier_totals.get(c, 0) + 1
        is_del = s.status == "delayed" or (
            s.actual_delivery_at is not None
            and s.expected_delivery_at is not None
            and s.actual_delivery_at > s.expected_delivery_at
        )
        if is_del:
            carrier_delays[c] = carrier_delays.get(c, 0) + 1

    for s in shipments:
        if s.status not in {"delivered", "delayed"}:
            continue
        c = s.carrier_name or "Unknown"
        c_rate = carrier_delays.get(c, 0) / max(carrier_totals.get(c, 1), 1)
        weight = float(s.total_weight_kg or 800.0)
        dist = 500.0 + (hash(f"{s.origin_name}->{s.destination_name}") % 1800)
        prio = _PRIORITY_RISK.get(s.priority or "normal", 0.45)
        exc = float(exception_counts.get(s.id, 0))
        y = 1 if s.status == "delayed" or (
            s.actual_delivery_at and s.expected_delivery_at and s.actual_delivery_at > s.expected_delivery_at
        ) else 0
        rows.append([dist, weight, prio, c_rate, exc])
        labels.append(y)

    observed_count = len(rows)
    uses_synthetic = observed_count < 30

    if uses_synthetic:
        digest = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:8], 16)
        rng = np.random.default_rng(digest)
        needed = max(120, 140 - observed_count)
        for _ in range(needed):
            dist = float(rng.uniform(120.0, 4200.0))
            weight = float(rng.uniform(150.0, 18000.0))
            prio = float(rng.choice([0.25, 0.45, 0.75, 1.0]))
            c_rate = float(rng.uniform(0.02, 0.55))
            exc = float(rng.poisson(0.5 if c_rate < 0.25 else 1.6))
            logit = (
                -2.65
                + 0.0005 * dist
                + 0.00004 * weight
                + 0.65 * prio
                + 3.6 * c_rate
                + 1.15 * exc
            )
            prob = 1.0 / (1.0 + np.exp(-logit))
            y = int(rng.uniform() < prob)
            rows.append([dist, weight, prio, c_rate, exc])
            labels.append(y)

    return np.asarray(rows, dtype=float), np.asarray(labels, dtype=int), uses_synthetic, observed_count


def predict_shipment_delay(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: DelayPredictionRequest,
) -> DelayPredictionResponse:
    """Train delay classification model, evaluate holdout metrics, and predict shipment risk."""
    shipments = list(
        db.scalars(select(Shipment).where(Shipment.organization_id == organization_id)).all()
    )
    exceptions = db.scalars(
        select(ShipmentException).where(ShipmentException.organization_id == organization_id)
    ).all()
    exc_counts: dict[str, int] = {}
    for ex in exceptions:
        exc_counts[ex.shipment_id] = exc_counts.get(ex.shipment_id, 0) + 1

    target_shipment: Shipment | None = None
    carrier_name = payload.carrier_name
    origin_name = payload.origin_name
    destination_name = payload.destination_name
    distance_km = payload.distance_km
    weight_kg = payload.weight_kg
    priority = payload.priority
    exc_cnt = payload.exception_count

    if payload.shipment_id:
        target_shipment = next((s for s in shipments if s.id == payload.shipment_id), None)
        if not target_shipment:
            raise NotFoundError("Shipment not found")
        carrier_name = target_shipment.carrier_name or carrier_name
        origin_name = target_shipment.origin_name
        destination_name = target_shipment.destination_name
        weight_kg = float(target_shipment.total_weight_kg or weight_kg)
        priority = target_shipment.priority or priority
        exc_cnt = max(exc_cnt, exc_counts.get(target_shipment.id, 0))
        if target_shipment.status == "delayed":
            exc_cnt = max(exc_cnt, 1)

    # Derive carrier historical delay rate from tenant shipments
    same_carrier = [s for s in shipments if (s.carrier_name or "").lower() == carrier_name.lower()]
    if payload.carrier_historical_delay_rate is not None:
        carrier_delay_rate = payload.carrier_historical_delay_rate
    elif same_carrier:
        delayed_c = sum(1 for s in same_carrier if s.status == "delayed")
        carrier_delay_rate = round(delayed_c / len(same_carrier), 4)
    else:
        carrier_delay_rate = 0.12

    X, y, uses_synthetic, obs_count = _build_training_dataset(organization_id, shipments, exc_counts)

    # Stratified deterministic split so holdout evaluation always includes both classes
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]
    pos_hold = max(2, len(pos_idx) // 5)
    neg_hold = max(2, len(neg_idx) // 5)
    val_idx = np.concatenate([pos_idx[-pos_hold:], neg_idx[-neg_hold:]])
    train_idx = np.concatenate([pos_idx[:-pos_hold], neg_idx[:-neg_hold]])
    if len(train_idx) < 8 or len(val_idx) < 4:
        split = max(8, int(len(X) * 0.8))
        train_idx = np.arange(0, split)
        val_idx = np.arange(split, len(X))

    val_clf, _, _ = fit_delay_classifier(X[train_idx], y[train_idx], _FEATURE_NAMES, payload.algorithm)
    val_probs = val_clf.predict_proba(X[val_idx])[:, 1]
    acc, f1, roc_auc = compute_binary_classification_metrics(y[val_idx], val_probs)

    full_clf, feat_imp, runtime_backend = fit_delay_classifier(X, y, _FEATURE_NAMES, payload.algorithm)

    target_vec = np.asarray(
        [[distance_km, weight_kg, _PRIORITY_RISK.get(priority, 0.45), carrier_delay_rate, float(exc_cnt)]],
        dtype=float,
    )
    delay_prob = round(float(full_clf.predict_proba(target_vec)[0, 1]), 4)
    if target_shipment and target_shipment.status == "delayed":
        delay_prob = max(delay_prob, 0.72)

    if delay_prob >= 0.75:
        risk_tier = "critical"
    elif delay_prob >= 0.55:
        risk_tier = "high"
    elif delay_prob >= 0.3:
        risk_tier = "medium"
    else:
        risk_tier = "low"

    # Confidence reflects distance from decision boundary calibrated by validation AUC
    margin_conf = abs(delay_prob - 0.5) * 2.0
    confidence = round(min(0.98, 0.52 + 0.30 * margin_conf + 0.18 * roc_auc), 4)

    base_eta = (
        target_shipment.expected_delivery_at
        if target_shipment and target_shipment.expected_delivery_at
        else datetime.now(timezone.utc) + timedelta(hours=max(12.0, distance_km / 55.0))
    )
    if base_eta.tzinfo is None:
        base_eta = base_eta.replace(tzinfo=timezone.utc)
    predicted_delay_hours = round(delay_prob * (6.0 + exc_cnt * 10.0 + distance_km / 250.0), 2)
    est_delivery_at = base_eta + timedelta(hours=predicted_delay_hours)

    explanations = {
        "carrier_delay_rate": f"Observed carrier delay rate is {round(carrier_delay_rate * 100, 1)}%.",
        "exception_count": f"{exc_cnt} active/historical shipment exception(s) recorded.",
        "distance_km": f"Estimated transit lane distance is {distance_km:.0f} km.",
        "weight_kg": f"Cargo payload weight is {weight_kg:.1f} kg.",
        "priority_urgency": f"Dispatch priority level is '{priority}'.",
    }
    factors = [
        DelayContributingFactor(
            feature=k,
            impact_weight=v,
            explanation=explanations.get(k, k),
        )
        for k, v in sorted(feat_imp.items(), key=lambda kv: kv[1], reverse=True)
    ]

    meta = {
        "observed_shipment_samples": obs_count,
        "total_training_samples": len(X),
        "runtime_backend": runtime_backend,
    }

    row = DelayPredictionRecord(
        organization_id=organization_id,
        shipment_id=target_shipment.id if target_shipment else None,
        carrier_name=carrier_name,
        origin_name=origin_name,
        destination_name=destination_name,
        delay_probability=delay_prob,
        predicted_delay_hours=predicted_delay_hours,
        risk_tier=risk_tier,
        confidence_score=confidence,
        estimated_delivery_at=est_delivery_at,
        model_accuracy=acc,
        model_f1=f1,
        model_roc_auc=roc_auc,
        uses_synthetic_training=uses_synthetic,
        contributing_factors_json=json.dumps([f.model_dump() for f in factors]),
        metadata_json=json.dumps(meta),
        created_by_user_id=actor.id,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="intelligence.delay_prediction.run",
        entity_type="delay_prediction_record",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _to_response(row)


def _to_response(row: DelayPredictionRecord) -> DelayPredictionResponse:
    return DelayPredictionResponse(
        id=row.id,
        organization_id=row.organization_id,
        shipment_id=row.shipment_id,
        carrier_name=row.carrier_name,
        origin_name=row.origin_name,
        destination_name=row.destination_name,
        delay_probability=row.delay_probability,
        predicted_delay_hours=row.predicted_delay_hours,
        risk_tier=row.risk_tier,
        confidence_score=row.confidence_score,
        estimated_delivery_at=row.estimated_delivery_at,
        model_accuracy=row.model_accuracy,
        model_f1=row.model_f1,
        model_roc_auc=row.model_roc_auc,
        uses_synthetic_training=row.uses_synthetic_training,
        contributing_factors=[DelayContributingFactor(**f) for f in json.loads(row.contributing_factors_json)],
        metadata=json.loads(row.metadata_json),
        created_at=row.created_at,
    )


def list_delay_predictions(db: Session, *, organization_id: str) -> list[DelayPredictionResponse]:
    rows = db.scalars(
        select(DelayPredictionRecord)
        .where(DelayPredictionRecord.organization_id == organization_id)
        .order_by(DelayPredictionRecord.created_at.desc())
        .limit(50)
    ).all()
    return [_to_response(r) for r in rows]
