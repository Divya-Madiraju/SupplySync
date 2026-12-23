"""Service layer for configurable Monitoring Alert Rules across all supply chain domains."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.monitoring import AlertEvaluationEvent, AlertRule
from app.schemas.monitoring import (
    AlertEvaluationEventResponse,
    AlertRuleCreate,
    AlertRuleResponse,
    AlertRuleUpdate,
)
from app.services.auth_service import record_audit_event

SUPPORTED_METRICS: dict[str, set[str]] = {
    "inventory": {"quantity_on_hand", "low_stock_gap", "expiring_days"},
    "shipment": {"delay_minutes", "overdue_hours", "delayed_flag"},
    "supplier": {"delay_rate_pct", "reliability_score", "risk_score"},
    "compliance": {"open_violations", "expiring_cert_days"},
    "contract": {"expiring_days", "sla_breach_count"},
    "quality": {"quality_score", "defect_rate_pct", "open_capa_count"},
    "finance": {"overdue_payment_days", "invoice_variance_pct"},
    "risk": {"open_excursions", "active_recalls", "open_anomalies"},
}


def _rule_to_response(row: AlertRule) -> AlertRuleResponse:
    return AlertRuleResponse(
        id=row.id,
        organization_id=row.organization_id,
        name=row.name,
        description=row.description,
        domain=row.domain,
        metric_key=row.metric_key,
        operator=row.operator,
        threshold_value=row.threshold_value,
        severity=row.severity,
        cooldown_minutes=row.cooldown_minutes,
        channels=json.loads(row.channels_json),
        is_enabled=row.is_enabled,
        last_triggered_at=row.last_triggered_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def event_to_response(row: AlertEvaluationEvent) -> AlertEvaluationEventResponse:
    return AlertEvaluationEventResponse(
        id=row.id,
        organization_id=row.organization_id,
        rule_id=row.rule_id,
        domain=row.domain,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        metric_value=row.metric_value,
        severity=row.severity,
        title=row.title,
        message=row.message,
        dedup_key=row.dedup_key,
        correlation_id=row.correlation_id,
        created_at=row.created_at,
    )


def _validate_metric_for_domain(domain: str, metric_key: str) -> None:
    allowed = SUPPORTED_METRICS.get(domain, set())
    if metric_key not in allowed:
        raise ValidationDomainError(
            f"Unsupported metric_key '{metric_key}' for domain '{domain}'. Supported: {sorted(allowed)}"
        )


def create_alert_rule(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: AlertRuleCreate,
) -> AlertRuleResponse:
    _validate_metric_for_domain(payload.domain, payload.metric_key)
    row = AlertRule(
        organization_id=organization_id,
        name=payload.name.strip(),
        description=payload.description,
        domain=payload.domain,
        metric_key=payload.metric_key,
        operator=payload.operator,
        threshold_value=payload.threshold_value,
        severity=payload.severity,
        cooldown_minutes=payload.cooldown_minutes,
        channels_json=json.dumps(list(dict.fromkeys(payload.channels or ["in_app"]))),
        is_enabled=payload.is_enabled,
        created_by_user_id=actor.id,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="monitoring.alert_rule.created",
        entity_type="alert_rule",
        entity_id=row.id,
        details={"domain": row.domain, "metric_key": row.metric_key},
    )
    db.commit()
    db.refresh(row)
    return _rule_to_response(row)


def list_alert_rules(
    db: Session,
    *,
    organization_id: str,
    domain: str | None = None,
) -> list[AlertRuleResponse]:
    stmt = select(AlertRule).where(AlertRule.organization_id == organization_id)
    if domain:
        stmt = stmt.where(AlertRule.domain == domain)
    rows = db.scalars(stmt.order_by(AlertRule.created_at.desc())).all()
    return [_rule_to_response(r) for r in rows]


def update_alert_rule(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    rule_id: str,
    payload: AlertRuleUpdate,
) -> AlertRuleResponse:
    row = db.scalar(
        select(AlertRule).where(
            AlertRule.id == rule_id, AlertRule.organization_id == organization_id
        )
    )
    if not row:
        raise NotFoundError("Alert rule not found")

    data = payload.model_dump(exclude_unset=True)
    if "channels" in data:
        channels = data.pop("channels")
        row.channels_json = json.dumps(list(dict.fromkeys(channels or ["in_app"])))
    for k, v in data.items():
        setattr(row, k, v)

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="monitoring.alert_rule.updated",
        entity_type="alert_rule",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _rule_to_response(row)


def delete_alert_rule(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    rule_id: str,
) -> None:
    row = db.scalar(
        select(AlertRule).where(
            AlertRule.id == rule_id, AlertRule.organization_id == organization_id
        )
    )
    if not row:
        raise NotFoundError("Alert rule not found")
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="monitoring.alert_rule.deleted",
        entity_type="alert_rule",
        entity_id=row.id,
    )
    db.delete(row)
    db.commit()


def list_alert_events(
    db: Session,
    *,
    organization_id: str,
    domain: str | None = None,
) -> list[AlertEvaluationEventResponse]:
    stmt = select(AlertEvaluationEvent).where(
        AlertEvaluationEvent.organization_id == organization_id
    )
    if domain:
        stmt = stmt.where(AlertEvaluationEvent.domain == domain)
    rows = db.scalars(stmt.order_by(AlertEvaluationEvent.created_at.desc()).limit(100)).all()
    return [event_to_response(r) for r in rows]
