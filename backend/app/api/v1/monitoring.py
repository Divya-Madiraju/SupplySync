"""Real-Time Monitoring & Alert Rules REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.monitoring import (
    AlertEvaluationEventResponse,
    AlertRuleCreate,
    AlertRuleResponse,
    AlertRuleUpdate,
    MonitoringEvaluateResponse,
)
from app.services.alert_rule_service import (
    SUPPORTED_METRICS,
    create_alert_rule,
    delete_alert_rule,
    list_alert_events,
    list_alert_rules,
    update_alert_rule,
)
from app.services.monitoring_evaluator_service import evaluate_alert_rules

router = APIRouter(prefix="/monitoring")


@router.get("/metrics-catalog")
def get_monitoring_metrics_catalog(
    current_user: User = Depends(require_permissions("automation:read")),
) -> dict[str, list[str]]:
    """Return supported monitoring domains and metric keys for rule configuration."""
    return {k: sorted(v) for k, v in SUPPORTED_METRICS.items()}


@router.post("/rules", response_model=AlertRuleResponse, status_code=status.HTTP_201_CREATED)
def post_alert_rule(
    payload: AlertRuleCreate,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> AlertRuleResponse:
    return create_alert_rule(
        db, organization_id=current_user.organization_id, actor=current_user, payload=payload
    )


@router.get("/rules", response_model=list[AlertRuleResponse])
def get_alert_rules(
    domain: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> list[AlertRuleResponse]:
    return list_alert_rules(db, organization_id=current_user.organization_id, domain=domain)


@router.patch("/rules/{rule_id}", response_model=AlertRuleResponse)
def patch_alert_rule(
    rule_id: str,
    payload: AlertRuleUpdate,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> AlertRuleResponse:
    return update_alert_rule(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        rule_id=rule_id,
        payload=payload,
    )


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_alert_rule(
    rule_id: str,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> Response:
    delete_alert_rule(
        db, organization_id=current_user.organization_id, actor=current_user, rule_id=rule_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/events", response_model=list[AlertEvaluationEventResponse])
def get_alert_events(
    domain: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> list[AlertEvaluationEventResponse]:
    return list_alert_events(db, organization_id=current_user.organization_id, domain=domain)


@router.post("/evaluate", response_model=MonitoringEvaluateResponse)
def post_evaluate_rules(
    domain: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> MonitoringEvaluateResponse:
    return evaluate_alert_rules(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        domain=domain,
    )
