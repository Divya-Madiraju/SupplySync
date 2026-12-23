"""Operational Telemetry, Correlation Tracking, and Prometheus Metrics Service."""

from __future__ import annotations

from datetime import timedelta

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Gauge, generate_latest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.logging import correlation_id_ctx
from app.models.automation import BackgroundJobRecord, ScheduledReportConfig, ScheduledReportRun
from app.models.monitoring import AlertEvaluationEvent, AlertRule
from app.models.notifications import NotificationDeliveryAttempt, NotificationMessage
from app.models.workflows import WorkflowInstance
from app.schemas.automation import ObservabilitySummaryResponse
from app.services.job_queue_service import get_job_queue_backend


def get_observability_summary(
    db: Session, *, organization_id: str
) -> ObservabilitySummaryResponse:
    """Aggregate tenant-scoped operational health, queue, delivery, and correlation metrics."""
    now = utc_now()
    since_24h = now - timedelta(hours=24)

    jobs_counts_raw = dict(
        db.execute(
            select(BackgroundJobRecord.status, func.count(BackgroundJobRecord.id))
            .where(BackgroundJobRecord.organization_id == organization_id)
            .group_by(BackgroundJobRecord.status)
        ).all()
    )
    jobs_by_status = {str(k): int(v) for k, v in jobs_counts_raw.items()}

    delivery_counts_raw = dict(
        db.execute(
            select(NotificationDeliveryAttempt.status, func.count(NotificationDeliveryAttempt.id))
            .where(NotificationDeliveryAttempt.organization_id == organization_id)
            .group_by(NotificationDeliveryAttempt.status)
        ).all()
    )
    delivery_by_status = {str(k): int(v) for k, v in delivery_counts_raw.items()}

    avg_latency = db.scalar(
        select(func.avg(NotificationDeliveryAttempt.latency_ms)).where(
            NotificationDeliveryAttempt.organization_id == organization_id,
            NotificationDeliveryAttempt.latency_ms.is_not(None),
        )
    )

    alert_rules_active = int(
        db.scalar(
            select(func.count(AlertRule.id)).where(
                AlertRule.organization_id == organization_id,
                AlertRule.is_enabled.is_(True),
            )
        )
        or 0
    )
    alert_events_24h = int(
        db.scalar(
            select(func.count(AlertEvaluationEvent.id)).where(
                AlertEvaluationEvent.organization_id == organization_id,
                AlertEvaluationEvent.created_at >= since_24h,
            )
        )
        or 0
    )
    notifications_unread = int(
        db.scalar(
            select(func.count(NotificationMessage.id)).where(
                NotificationMessage.organization_id == organization_id,
                NotificationMessage.is_read.is_(False),
            )
        )
        or 0
    )
    active_workflows = int(
        db.scalar(
            select(func.count(WorkflowInstance.id)).where(
                WorkflowInstance.organization_id == organization_id,
                WorkflowInstance.current_state.in_(("pending_level_1", "pending_level_2")),
            )
        )
        or 0
    )
    scheduled_reports_active = int(
        db.scalar(
            select(func.count(ScheduledReportConfig.id)).where(
                ScheduledReportConfig.organization_id == organization_id,
                ScheduledReportConfig.is_active.is_(True),
            )
        )
        or 0
    )
    recent_report_runs_completed = int(
        db.scalar(
            select(func.count(ScheduledReportRun.id)).where(
                ScheduledReportRun.organization_id == organization_id,
                ScheduledReportRun.status == "completed",
            )
        )
        or 0
    )

    recent_job_corrs = db.scalars(
        select(BackgroundJobRecord.correlation_id)
        .where(
            BackgroundJobRecord.organization_id == organization_id,
            BackgroundJobRecord.correlation_id.is_not(None),
        )
        .order_by(BackgroundJobRecord.created_at.desc())
        .limit(8)
    ).all()
    recent_alert_corrs = db.scalars(
        select(AlertEvaluationEvent.correlation_id)
        .where(
            AlertEvaluationEvent.organization_id == organization_id,
            AlertEvaluationEvent.correlation_id.is_not(None),
        )
        .order_by(AlertEvaluationEvent.created_at.desc())
        .limit(8)
    ).all()
    recent_corrs = list(dict.fromkeys([c for c in [*recent_job_corrs, *recent_alert_corrs] if c]))[:10]

    return ObservabilitySummaryResponse(
        correlation_id=correlation_id_ctx.get(),
        queue_backend=get_job_queue_backend().backend_name,
        jobs_by_status=jobs_by_status,
        dlq_jobs_count=jobs_by_status.get("dead_letter", 0),
        alert_rules_active=alert_rules_active,
        alert_events_24h=alert_events_24h,
        notifications_unread=notifications_unread,
        delivery_attempts_by_status=delivery_by_status,
        avg_delivery_latency_ms=round(float(avg_latency or 0.0), 2),
        active_workflows=active_workflows,
        scheduled_reports_active=scheduled_reports_active,
        recent_report_runs_completed=recent_report_runs_completed,
        recent_correlation_ids=recent_corrs,
    )


def render_prometheus_metrics(db: Session, *, organization_id: str) -> tuple[bytes, str]:
    """Render live Prometheus exposition metrics scoped cleanly to the caller's tenant."""
    summary = get_observability_summary(db, organization_id=organization_id)
    registry = CollectorRegistry()

    jobs_gauge = Gauge(
        "supplysync_background_jobs_total",
        "Background job counts by execution status",
        ["status"],
        registry=registry,
    )
    for status_name in ("queued", "running", "retrying", "completed", "dead_letter"):
        jobs_gauge.labels(status=status_name).set(summary.jobs_by_status.get(status_name, 0))

    delivery_gauge = Gauge(
        "supplysync_notification_deliveries_total",
        "Notification delivery attempt counts by status",
        ["status"],
        registry=registry,
    )
    for status_name in ("queued", "delivered", "failed", "dead_letter", "skipped_unconfigured"):
        delivery_gauge.labels(status=status_name).set(
            summary.delivery_attempts_by_status.get(status_name, 0)
        )

    Gauge(
        "supplysync_notification_delivery_latency_ms_avg",
        "Average notification delivery latency in milliseconds",
        registry=registry,
    ).set(summary.avg_delivery_latency_ms)

    Gauge(
        "supplysync_alert_events_24h_total",
        "Triggered monitoring alert events over trailing 24 hours",
        registry=registry,
    ).set(summary.alert_events_24h)

    Gauge(
        "supplysync_active_workflows_total",
        "Active pending approval workflow instances",
        registry=registry,
    ).set(summary.active_workflows)

    Gauge(
        "supplysync_scheduled_reports_active_total",
        "Enabled scheduled reporting jobs",
        registry=registry,
    ).set(summary.scheduled_reports_active)

    return generate_latest(registry), CONTENT_TYPE_LATEST
