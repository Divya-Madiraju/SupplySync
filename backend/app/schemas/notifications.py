"""Pydantic schemas for In-App Notifications, Preferences & Delivery History."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class NotificationPreferenceUpdate(BaseModel):
    in_app_enabled: Optional[bool] = None
    webhook_enabled: Optional[bool] = None
    email_enabled: Optional[bool] = None
    email_address: Optional[str] = Field(default=None, max_length=255)
    min_severity: Optional[Literal["info", "warning", "high", "critical"]] = None
    muted_domains: Optional[list[str]] = None


class NotificationPreferenceResponse(BaseModel):
    id: str
    organization_id: str
    user_id: Optional[str]
    in_app_enabled: bool
    webhook_enabled: bool
    email_enabled: bool
    email_address: Optional[str]
    min_severity: str
    muted_domains: list[str]
    updated_at: datetime


class NotificationResponse(BaseModel):
    id: str
    organization_id: str
    recipient_user_id: Optional[str]
    alert_event_id: Optional[str]
    domain: str
    severity: str
    title: str
    message: str
    metadata: dict[str, Any]
    is_read: bool
    read_at: Optional[datetime]
    correlation_id: Optional[str]
    created_at: datetime


class NotificationDeliveryAttemptResponse(BaseModel):
    id: str
    organization_id: str
    notification_id: str
    channel: str
    target: str
    status: str
    attempt_number: int
    http_status: Optional[int]
    response_excerpt: Optional[str]
    error_message: Optional[str]
    latency_ms: Optional[int]
    correlation_id: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]


class ManualNotificationCreate(BaseModel):
    domain: str = Field(default="system", max_length=32)
    severity: Literal["info", "warning", "high", "critical"] = "info"
    title: str = Field(min_length=2, max_length=200)
    message: str = Field(min_length=2)
    recipient_user_id: Optional[str] = None
    channels: list[Literal["in_app", "webhook", "email"]] = Field(default_factory=lambda: ["in_app"])
