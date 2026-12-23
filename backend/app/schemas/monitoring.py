"""Pydantic schemas for Real-Time Monitoring Alert Rules & Evaluation Events."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

AlertDomain = Literal[
    "inventory",
    "shipment",
    "supplier",
    "compliance",
    "contract",
    "quality",
    "finance",
    "risk",
]
AlertOperator = Literal["lt", "lte", "gt", "gte", "eq"]
AlertSeverity = Literal["info", "warning", "high", "critical"]
AlertChannel = Literal["in_app", "webhook", "email"]


class AlertRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=255)
    domain: AlertDomain
    metric_key: str = Field(min_length=2, max_length=64)
    operator: AlertOperator = "lte"
    threshold_value: float
    severity: AlertSeverity = "warning"
    cooldown_minutes: int = Field(default=60, ge=0, le=10080)
    channels: list[AlertChannel] = Field(default_factory=lambda: ["in_app"])
    is_enabled: bool = True


class AlertRuleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=255)
    operator: Optional[AlertOperator] = None
    threshold_value: Optional[float] = None
    severity: Optional[AlertSeverity] = None
    cooldown_minutes: Optional[int] = Field(default=None, ge=0, le=10080)
    channels: Optional[list[AlertChannel]] = None
    is_enabled: Optional[bool] = None


class AlertRuleResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    description: Optional[str]
    domain: str
    metric_key: str
    operator: str
    threshold_value: float
    severity: str
    cooldown_minutes: int
    channels: list[str]
    is_enabled: bool
    last_triggered_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class AlertEvaluationEventResponse(BaseModel):
    id: str
    organization_id: str
    rule_id: str
    domain: str
    entity_type: str
    entity_id: str
    metric_value: float
    severity: str
    title: str
    message: str
    dedup_key: str
    correlation_id: Optional[str]
    created_at: datetime


class MonitoringEvaluateResponse(BaseModel):
    rules_evaluated: int
    events_triggered: int
    suppressed_by_cooldown: int
    notifications_queued: int
    correlation_id: Optional[str]
    events: list[AlertEvaluationEventResponse]
