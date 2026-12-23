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
