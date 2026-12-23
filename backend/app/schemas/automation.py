"""Pydantic schemas for Background Job Queue, DLQ, and Worker Execution."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

JobType = Literal[
    "evaluate_alert_rules",
    "dispatch_webhooks",
    "dispatch_emails",
    "generate_scheduled_report",
]


class BackgroundJobEnqueue(BaseModel):
    job_type: JobType
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    max_retries: int = Field(default=3, ge=0, le=10)


class BackgroundJobResponse(BaseModel):
    id: str
    organization_id: str
    job_type: str
    idempotency_key: Optional[str]
    payload: dict[str, Any]
    status: str
    attempt_count: int
    max_retries: int
    next_run_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    lease_expires_at: Optional[datetime]
    worker_id: Optional[str]
    correlation_id: Optional[str]
    result: Optional[dict[str, Any]]
    error_message: Optional[str]
    dlq_reason: Optional[str]
    created_at: datetime
    updated_at: datetime
    deduplicated: bool = False


class JobQueueSummary(BaseModel):
    backend: str
    queued_count: int
    running_count: int
    retrying_count: int
    completed_count: int
    dead_letter_count: int


class WorkerProcessResult(BaseModel):
    worker_id: str
    processed_count: int
    completed_count: int
    retrying_count: int
    dead_letter_count: int
    job_ids: list[str]


ReportType = Literal[
    "executive_kpi",
    "inventory_health",
    "supplier_performance",
    "procurement_spend",
    "finance_payables",
    "delay_risk",
]
ReportCadence = Literal["daily", "weekly", "monthly"]


class ScheduledReportCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    report_type: ReportType
    cadence: ReportCadence = "daily"
    delivery_channels: list[str] = Field(default_factory=lambda: ["in_app"])
    recipients: list[str] = Field(default_factory=list)
    is_active: bool = True


class ScheduledReportUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    cadence: Optional[ReportCadence] = None
    delivery_channels: Optional[list[str]] = None
    recipients: Optional[list[str]] = None
    is_active: Optional[bool] = None


class ScheduledReportResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    report_type: str
    cadence: str
    delivery_channels: list[str]
    recipients: list[str]
    is_active: bool
    next_run_at: datetime
    last_run_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class ScheduledReportRunResponse(BaseModel):
    id: str
    organization_id: str
    report_config_id: str
    report_type: str
    status: str
    triggered_by: str
    correlation_id: Optional[str]
    row_count: int
    summary: dict[str, Any]
    error_message: Optional[str]
    completed_at: Optional[datetime]
    created_at: datetime


class ObservabilitySummaryResponse(BaseModel):
    correlation_id: Optional[str]
    queue_backend: str
    jobs_by_status: dict[str, int]
    dlq_jobs_count: int
    alert_rules_active: int
    alert_events_24h: int
    notifications_unread: int
    delivery_attempts_by_status: dict[str, int]
    avg_delivery_latency_ms: float
    active_workflows: int
    scheduled_reports_active: int
    recent_report_runs_completed: int
    recent_correlation_ids: list[str]
