"""Automation Engine REST API routes for background jobs, worker ticks, and DLQ recovery."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.automation import (
    BackgroundJobEnqueue,
    BackgroundJobResponse,
    JobQueueSummary,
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
from app.services.worker_service import process_pending_jobs

router = APIRouter(prefix="/automation")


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
