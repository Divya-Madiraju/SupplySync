"""Rule evaluation engine scanning operational supply chain entities against AlertRules."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import correlation_id_ctx
from app.models.auth import User
from app.models.monitoring import AlertEvaluationEvent, AlertRule
from app.models.quality import CorrectiveActionRequest, QualityInspection
from app.models.shipment import Shipment, ShipmentTrackingEvent
from app.models.warehouse_inventory import InventoryItem
from app.schemas.monitoring import MonitoringEvaluateResponse
from app.services.alert_rule_service import event_to_response
from app.services.auth_service import record_audit_event

logger = logging.getLogger("supplysync.monitoring")


def _matches_threshold(value: float, operator: str, threshold: float) -> bool:
    if operator == "lt":
        return value < threshold
    if operator == "lte":
        return value <= threshold
    if operator == "gt":
        return value > threshold
    if operator == "gte":
        return value >= threshold
    if operator == "eq":
        return abs(value - threshold) < 1e-6
    return False


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _eval_inventory(db: Session, organization_id: str, rule: AlertRule) -> list[tuple[str, str, float, str, str]]:
    items = db.scalars(
        select(InventoryItem).where(InventoryItem.organization_id == organization_id)
    ).all()
    today = datetime.now(timezone.utc).date()
    hits: list[tuple[str, str, float, str, str]] = []
    for item in items:
        qoh = float(item.quantity_on_hand or 0)
        rop = float(item.reorder_point or 0)
        if rule.metric_key == "quantity_on_hand":
            val = qoh
            if _matches_threshold(val, rule.operator, rule.threshold_value):
                hits.append(
                    (
                        "inventory_item",
                        item.id,
                        val,
                        f"Low Stock Alert ({rule.name})",
                        f"Inventory item {item.id[:8]} in warehouse {item.warehouse_id[:8]} has {qoh:.0f} units on hand (threshold {rule.operator} {rule.threshold_value}).",
                    )
                )
        elif rule.metric_key == "low_stock_gap":
            gap = max(0.0, rop - qoh)
            if _matches_threshold(gap, rule.operator, rule.threshold_value):
                hits.append(
                    (
                        "inventory_item",
                        item.id,
                        gap,
                        f"Reorder Point Deficit ({rule.name})",
                        f"Stock is {gap:.0f} unit(s) below ROP ({rop:.0f}) for product {item.product_id[:8]}.",
                    )
                )
        elif rule.metric_key == "expiring_days" and item.expiry_date is not None:
            exp_d = item.expiry_date.date() if isinstance(item.expiry_date, datetime) else item.expiry_date
            days_left = float((exp_d - today).days)
            if _matches_threshold(days_left, rule.operator, rule.threshold_value):
                hits.append(
                    (
                        "inventory_item",
                        item.id,
                        days_left,
                        f"Expiring Lot Alert ({rule.name})",
                        f"Lot {item.lot_number or item.id[:8]} expires in {days_left:.0f} day(s).",
                    )
                )
    return hits


def _eval_shipment(db: Session, organization_id: str, rule: AlertRule) -> list[tuple[str, str, float, str, str]]:
    shipments = db.scalars(
        select(Shipment).where(Shipment.organization_id == organization_id)
    ).all()
    events = db.scalars(
        select(ShipmentTrackingEvent).where(
            ShipmentTrackingEvent.organization_id == organization_id
        )
    ).all()
    max_delay_by_ship: dict[str, int] = {}
    for ev in events:
        max_delay_by_ship[ev.shipment_id] = max(
            max_delay_by_ship.get(ev.shipment_id, 0), int(ev.delay_minutes or 0)
        )

    now = datetime.now(timezone.utc)
    hits: list[tuple[str, str, float, str, str]] = []
    for sh in shipments:
        if rule.metric_key == "delay_minutes":
            val = float(max_delay_by_ship.get(sh.id, 0))
            if _matches_threshold(val, rule.operator, rule.threshold_value):
                hits.append(
                    (
                        "shipment",
                        sh.id,
                        val,
                        f"Shipment Delay Threshold ({rule.name})",
                        f"Shipment {sh.shipment_number} recorded {val:.0f} delay minutes.",
                    )
                )
        elif rule.metric_key == "overdue_hours" and sh.expected_delivery_at and sh.status != "delivered":
            exp = _ensure_utc(sh.expected_delivery_at)
            assert exp is not None
            hrs = max(0.0, (now - exp).total_seconds() / 3600.0)
            if _matches_threshold(hrs, rule.operator, rule.threshold_value):
                hits.append(
                    (
                        "shipment",
                        sh.id,
                        round(hrs, 2),
                        f"Overdue Shipment Alert ({rule.name})",
                        f"Shipment {sh.shipment_number} is {hrs:.1f}h overdue past expected arrival.",
                    )
                )
        elif rule.metric_key == "delayed_flag":
            val = 1.0 if sh.status == "delayed" else 0.0
            if _matches_threshold(val, rule.operator, rule.threshold_value):
                hits.append(
                    (
                        "shipment",
                        sh.id,
                        val,
                        f"Delayed Shipment Status ({rule.name})",
                        f"Shipment {sh.shipment_number} ({sh.origin_name} -> {sh.destination_name}) is flagged delayed.",
                    )
                )
    return hits


def _eval_quality(db: Session, organization_id: str, rule: AlertRule) -> list[tuple[str, str, float, str, str]]:
    inspections = db.scalars(
        select(QualityInspection).where(QualityInspection.organization_id == organization_id)
    ).all()
    capas = db.scalars(
        select(CorrectiveActionRequest).where(
            CorrectiveActionRequest.organization_id == organization_id
        )
    ).all()
    hits: list[tuple[str, str, float, str, str]] = []
    if rule.metric_key in {"quality_score", "defect_rate_pct"}:
        for qi in inspections:
            if rule.metric_key == "quality_score":
                val = float(qi.quality_score or 0)
            else:
                insp = int(qi.inspected_quantity or 0)
                rej = int(qi.rejected_quantity or 0)
                val = round((rej / insp) * 100.0, 2) if insp > 0 else 0.0
            if _matches_threshold(val, rule.operator, rule.threshold_value):
                hits.append(
                    (
                        "quality_inspection",
                        qi.id,
                        val,
                        f"Quality Threshold Breach ({rule.name})",
                        f"Inspection {qi.inspection_number} triggered {rule.metric_key}={val:.2f}.",
                    )
                )
    elif rule.metric_key == "open_capa_count":
        open_capas = [c for c in capas if c.status not in ("closed", "verified")]
        cnt = float(len(open_capas))
        if _matches_threshold(cnt, rule.operator, rule.threshold_value):
            hits.append(
                (
                    "organization",
                    organization_id,
                    cnt,
                    f"Open CAPA Backlog Alert ({rule.name})",
                    f"{len(open_capas)} corrective action request(s) remain open.",
                )
            )
    return hits


DomainEvaluator = Callable[[Session, str, AlertRule], list[tuple[str, str, float, str, str]]]

DOMAIN_EVALUATORS: dict[str, DomainEvaluator] = {
    "inventory": _eval_inventory,
    "shipment": _eval_shipment,
    "quality": _eval_quality,
}


def evaluate_alert_rules(
    db: Session,
    *,
    organization_id: str,
    actor: User | None = None,
    domain: str | None = None,
    dispatch_notifications: bool = True,
) -> MonitoringEvaluateResponse:
    """Evaluate active AlertRules for an organization, respecting dedup & cooldown windows."""
    stmt = select(AlertRule).where(
        AlertRule.organization_id == organization_id, AlertRule.is_enabled.is_(True)
    )
    if domain:
        stmt = stmt.where(AlertRule.domain == domain)
    rules = db.scalars(stmt).all()

    now = datetime.now(timezone.utc)
    corr_id = correlation_id_ctx.get()
    suppressed = 0
    triggered_rows: list[AlertEvaluationEvent] = []
    notifications_queued = 0

    for rule in rules:
        evaluator = DOMAIN_EVALUATORS.get(rule.domain)
        if not evaluator:
            continue
        candidates = evaluator(db, organization_id, rule)
        cutoff = now - timedelta(minutes=int(rule.cooldown_minutes or 0))
        rule_fired = False

        for entity_type, entity_id, metric_val, title, message in candidates:
            dedup_key = f"{rule.id}:{entity_type}:{entity_id}"
            if rule.cooldown_minutes > 0:
                recent = db.scalar(
                    select(AlertEvaluationEvent)
                    .where(
                        AlertEvaluationEvent.organization_id == organization_id,
                        AlertEvaluationEvent.dedup_key == dedup_key,
                        AlertEvaluationEvent.created_at >= cutoff,
                    )
                    .limit(1)
                )
                if recent is not None:
                    suppressed += 1
                    continue

            ev = AlertEvaluationEvent(
                organization_id=organization_id,
                rule_id=rule.id,
                domain=rule.domain,
                entity_type=entity_type,
                entity_id=entity_id,
                metric_value=metric_val,
                severity=rule.severity,
                title=title,
                message=message,
                dedup_key=dedup_key,
                correlation_id=corr_id,
            )
            db.add(ev)
            db.flush()
            triggered_rows.append(ev)
            rule_fired = True

        if rule_fired:
            rule.last_triggered_at = now

    if actor is not None:
        record_audit_event(
            db,
            organization_id=organization_id,
            actor_user_id=actor.id,
            action="monitoring.rules.evaluated",
            entity_type="organization",
            entity_id=organization_id,
            details={
                "rules_evaluated": len(rules),
                "events_triggered": len(triggered_rows),
                "suppressed_by_cooldown": suppressed,
            },
        )
    db.commit()

    logger.info(
        "Monitoring rules evaluated",
        extra={
            "organization_id": organization_id,
            "rules_evaluated": len(rules),
            "events_triggered": len(triggered_rows),
            "suppressed": suppressed,
        },
    )

    return MonitoringEvaluateResponse(
        rules_evaluated=len(rules),
        events_triggered=len(triggered_rows),
        suppressed_by_cooldown=suppressed,
        notifications_queued=notifications_queued,
        correlation_id=corr_id,
        events=[event_to_response(e) for e in triggered_rows],
    )
