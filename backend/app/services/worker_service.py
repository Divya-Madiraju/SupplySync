"""Background worker job dispatcher and handler registry with correlation-ID propagation."""

from __future__ import annotations

import json
import logging
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.core.logging import correlation_id_ctx
from app.models.automation import BackgroundJobRecord
from app.schemas.automation import WorkerProcessResult
from app.services.email_delivery_service import dispatch_pending_emails
from app.services.job_queue_service import (
    claim_next_job,
    mark_job_completed,
    mark_job_failed,
    recover_stale_jobs,
)
from app.services.monitoring_evaluator_service import evaluate_alert_rules
from app.services.webhook_dispatch_service import dispatch_pending_webhooks

logger = logging.getLogger("supplysync.worker")

JobHandler = Callable[[Session, str, dict[str, Any]], dict[str, Any]]
_JOB_HANDLERS: dict[str, JobHandler] = {}


def register_job_handler(job_type: str, handler: JobHandler) -> None:
    """Register or override a background job handler."""
    _JOB_HANDLERS[job_type] = handler


def _handle_evaluate_alert_rules(
    db: Session, organization_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    res = evaluate_alert_rules(
        db,
        organization_id=organization_id,
        domain=payload.get("domain"),
        dispatch_notifications=bool(payload.get("dispatch_notifications", True)),
    )
    return {
        "rules_evaluated": res.rules_evaluated,
        "events_triggered": res.events_triggered,
        "suppressed_by_cooldown": res.suppressed_by_cooldown,
        "notifications_queued": res.notifications_queued,
    }


def _handle_dispatch_webhooks(
    db: Session, organization_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    res = dispatch_pending_webhooks(db, organization_id=organization_id)
    return {
        "processed_count": res.processed_count,
        "delivered_count": res.delivered_count,
        "failed_count": res.failed_count,
        "skipped_count": res.skipped_count,
    }


def _handle_dispatch_emails(
    db: Session, organization_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    res = dispatch_pending_emails(db, organization_id=organization_id)
    return {
        "processed_count": res.processed_count,
        "delivered_count": res.delivered_count,
        "failed_count": res.failed_count,
        "skipped_unconfigured_count": res.skipped_unconfigured_count,
    }


def _handle_generate_scheduled_report(
    db: Session, organization_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    # Deferred lazy import avoids circular imports before scheduled report PR #89
    from app.services.scheduled_report_service import execute_report_job

    return execute_report_job(db, organization_id=organization_id, payload=payload)


register_job_handler("evaluate_alert_rules", _handle_evaluate_alert_rules)
register_job_handler("dispatch_webhooks", _handle_dispatch_webhooks)
register_job_handler("dispatch_emails", _handle_dispatch_emails)
register_job_handler("generate_scheduled_report", _handle_generate_scheduled_report)


def execute_job(db: Session, job: BackgroundJobRecord) -> dict[str, Any]:
    """Execute a single claimed job inside its stored correlation_id context."""
    handler = _JOB_HANDLERS.get(job.job_type)
    if handler is None:
        raise ValueError(f"Unsupported background job_type '{job.job_type}'")
    payload = json.loads(job.payload_json or "{}")
    token = correlation_id_ctx.set(job.correlation_id or f"job-{job.id}")
    try:
        logger.info(
            "Executing background job",
            extra={
                "job_id": job.id,
                "job_type": job.job_type,
                "organization_id": job.organization_id,
                "attempt": job.attempt_count,
            },
        )
        return handler(db, job.organization_id, payload)
    finally:
        correlation_id_ctx.reset(token)


def process_pending_jobs(
    db: Session,
    *,
    organization_id: str | None = None,
    worker_id: str = "api-worker",
    max_jobs: int = 10,
) -> WorkerProcessResult:
    """Run a bounded worker tick recovering stale leases and draining up to max_jobs."""
    recover_stale_jobs(db, organization_id=organization_id)
    processed_ids: list[str] = []
    completed = 0
    retrying = 0
    dead_letter = 0

    for _ in range(max_jobs):
        job = claim_next_job(db, worker_id=worker_id, organization_id=organization_id)
        if job is None:
            break
        processed_ids.append(job.id)
        try:
            result = execute_job(db, job)
            mark_job_completed(db, job=job, result=result)
            completed += 1
        except Exception as exc:
            updated = mark_job_failed(db, job=job, error_message=str(exc))
            if updated.status == "dead_letter":
                dead_letter += 1
            else:
                retrying += 1

    return WorkerProcessResult(
        worker_id=worker_id,
        processed_count=len(processed_ids),
        completed_count=completed,
        retrying_count=retrying,
        dead_letter_count=dead_letter,
        job_ids=processed_ids,
    )
