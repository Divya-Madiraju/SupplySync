"""Automation Engine REST API routes for background jobs, worker ticks, and DLQ recovery."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.automation import (
    BackgroundJobEnqueue,
    BackgroundJobResponse,
    JobQueueSummary,
    ObservabilitySummaryResponse,
    ScheduledReportCreate,
    ScheduledReportResponse,
    ScheduledReportRunResponse,
    ScheduledReportUpdate,
    WorkerProcessResult,
)
from app.services.job_queue_service import (
    enqueue_job,
    get_job,
    get_queue_summary,
    list_jobs,
    recover_stale_jobs,
    retry_dead_letter_job,
)
from app.services.observability_service import (
    get_observability_summary,
    render_prometheus_metrics,
)
from app.services.scheduled_report_service import (
    create_scheduled_report,
    delete_scheduled_report,
    enqueue_due_reports,
    get_report_run_csv,
    list_report_runs,
    list_scheduled_reports,
    run_scheduled_report,
    update_scheduled_report,
)
from app.services.worker_service import process_pending_jobs

router = APIRouter(prefix="/automation")
metrics_router = APIRouter()


@metrics_router.get("/metrics")
def get_prometheus_metrics(
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> Response:
    payload, content_type = render_prometheus_metrics(
        db, organization_id=current_user.organization_id
    )
    return Response(content=payload, media_type=content_type)


@router.get("/observability", response_model=ObservabilitySummaryResponse)
def get_automation_observability(
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> ObservabilitySummaryResponse:
    return get_observability_summary(db, organization_id=current_user.organization_id)


@router.get("/jobs/summary", response_model=JobQueueSummary)
def job_queue_summary(
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> JobQueueSummary:
    return get_queue_summary(db, organization_id=current_user.organization_id)


@router.get("/jobs", response_model=list[BackgroundJobResponse])
def get_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    job_type: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> list[BackgroundJobResponse]:
    return list_jobs(
        db,
        organization_id=current_user.organization_id,
        status_filter=status_filter,
        job_type=job_type,
    )


@router.post("/jobs", response_model=BackgroundJobResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: BackgroundJobEnqueue,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> BackgroundJobResponse:
    return enqueue_job(
        db,
        organization_id=current_user.organization_id,
        job_type=payload.job_type,
        payload=payload.payload,
        idempotency_key=payload.idempotency_key,
        max_retries=payload.max_retries,
        actor=current_user,
    )


@router.post("/jobs/process", response_model=WorkerProcessResult)
def trigger_worker_tick(
    max_jobs: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> WorkerProcessResult:
    return process_pending_jobs(
        db,
        organization_id=current_user.organization_id,
        worker_id=f"api-{current_user.id[:8]}",
        max_jobs=max_jobs,
    )


@router.post("/jobs/recover-stale")
def trigger_stale_recovery(
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    recovered = recover_stale_jobs(db, organization_id=current_user.organization_id)
    return {"recovered_count": recovered}


@router.get("/jobs/{job_id}", response_model=BackgroundJobResponse)
def get_job_detail(
    job_id: str,
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> BackgroundJobResponse:
    return get_job(db, organization_id=current_user.organization_id, job_id=job_id)


@router.post("/jobs/{job_id}/retry", response_model=BackgroundJobResponse)
def retry_job(
    job_id: str,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> BackgroundJobResponse:
    return retry_dead_letter_job(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        job_id=job_id,
    )


@router.get("/reports", response_model=list[ScheduledReportResponse])
def get_scheduled_reports(
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> list[ScheduledReportResponse]:
    return list_scheduled_reports(db, organization_id=current_user.organization_id)


@router.post(
    "/reports",
    response_model=ScheduledReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_scheduled_report(
    payload: ScheduledReportCreate,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> ScheduledReportResponse:
    return create_scheduled_report(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.patch("/reports/{report_id}", response_model=ScheduledReportResponse)
def patch_scheduled_report(
    report_id: str,
    payload: ScheduledReportUpdate,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> ScheduledReportResponse:
    return update_scheduled_report(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        report_id=report_id,
        payload=payload,
    )


@router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_scheduled_report(
    report_id: str,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> Response:
    delete_scheduled_report(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        report_id=report_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/reports/run-due", response_model=list[BackgroundJobResponse])
def trigger_due_reports(
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> list[BackgroundJobResponse]:
    return enqueue_due_reports(
        db, organization_id=current_user.organization_id, actor=current_user
    )


@router.get("/reports/runs", response_model=list[ScheduledReportRunResponse])
def get_scheduled_report_runs(
    report_config_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> list[ScheduledReportRunResponse]:
    return list_report_runs(
        db,
        organization_id=current_user.organization_id,
        report_config_id=report_config_id,
    )


@router.get("/reports/runs/{run_id}/export")
def export_report_run_csv(
    run_id: str,
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> Response:
    filename, csv_content = get_report_run_csv(
        db, organization_id=current_user.organization_id, run_id=run_id
    )
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/reports/{report_id}/run", response_model=ScheduledReportRunResponse)
def execute_report_now(
    report_id: str,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> ScheduledReportRunResponse:
    return run_scheduled_report(
        db,
        organization_id=current_user.organization_id,
        report_id=report_id,
        actor=current_user,
        triggered_by="manual",
    )
