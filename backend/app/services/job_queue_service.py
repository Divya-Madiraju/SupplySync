"""Redis-backed background job queue with idempotency, retries, lease recovery & DLQ."""

from __future__ import annotations

import json
import threading
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Any

import redis
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utc_now
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.core.logging import correlation_id_ctx
from app.models.auth import User
from app.models.automation import BackgroundJobRecord
from app.schemas.automation import BackgroundJobResponse, JobQueueSummary
from app.services.auth_service import record_audit_event

QUEUE_KEY = "supplysync:jobs:queue"
DLQ_KEY = "supplysync:jobs:dlq"
LOCK_PREFIX = "supplysync:jobs:lock:"
HEARTBEAT_PREFIX = "supplysync:workers:heartbeat:"


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class _InMemoryQueueBackend:
    """Thread-safe fallback queue when Redis is offline in local dev environments."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._queue: deque[str] = deque()
        self._dlq: deque[str] = deque()
        self._locks: dict[str, datetime] = {}
        self.backend_name = "memory"

    def push(self, job_id: str) -> None:
        with self._lock:
            self._queue.append(job_id)

    def pop(self) -> str | None:
        with self._lock:
            return self._queue.popleft() if self._queue else None

    def push_dlq(self, job_id: str) -> None:
        with self._lock:
            self._dlq.append(job_id)

    def acquire_lock(self, job_id: str, ttl_seconds: int = 30) -> bool:
        now = utc_now()
        with self._lock:
            exp = self._locks.get(job_id)
            if exp and exp > now:
                return False
            self._locks[job_id] = now + timedelta(seconds=ttl_seconds)
            return True

    def release_lock(self, job_id: str) -> None:
        with self._lock:
            self._locks.pop(job_id, None)

    def record_heartbeat(self, worker_id: str, ttl_seconds: int = 60) -> None:
        return None


class RedisJobQueueBackend:
    """Redis List + SET NX lock queue backend with automatic memory fallback if Redis is down."""

    def __init__(self, redis_url: str | None = None) -> None:
        url = redis_url or get_settings().redis_url
        self._fallback = _InMemoryQueueBackend()
        self._client: redis.Redis | None = None
        self.backend_name = "memory"
        if url:
            try:
                client = redis.Redis.from_url(
                    url,
                    decode_responses=True,
                    socket_timeout=0.5,
                    socket_connect_timeout=0.3,
                )
                client.ping()
                self._client = client
                self.backend_name = "redis"
            except Exception:
                self._client = None
                self.backend_name = "memory"

    def push(self, job_id: str) -> None:
        if self._client is not None:
            try:
                self._client.lpush(QUEUE_KEY, job_id)
                return
            except Exception:
                pass
        self._fallback.push(job_id)

    def pop(self) -> str | None:
        if self._client is not None:
            try:
                val = self._client.rpop(QUEUE_KEY)
                if val is not None:
                    return str(val)
            except Exception:
                pass
        return self._fallback.pop()

    def push_dlq(self, job_id: str) -> None:
        if self._client is not None:
            try:
                self._client.lpush(DLQ_KEY, job_id)
                return
            except Exception:
                pass
        self._fallback.push_dlq(job_id)

    def acquire_lock(self, job_id: str, ttl_seconds: int = 30) -> bool:
        if self._client is not None:
            try:
                return bool(self._client.set(f"{LOCK_PREFIX}{job_id}", "1", nx=True, ex=ttl_seconds))
            except Exception:
                pass
        return self._fallback.acquire_lock(job_id, ttl_seconds=ttl_seconds)

    def release_lock(self, job_id: str) -> None:
        if self._client is not None:
            try:
                self._client.delete(f"{LOCK_PREFIX}{job_id}")
                return
            except Exception:
                pass
        self._fallback.release_lock(job_id)

    def record_heartbeat(self, worker_id: str, ttl_seconds: int = 60) -> None:
        if self._client is not None:
            try:
                self._client.set(f"{HEARTBEAT_PREFIX}{worker_id}", utc_now().isoformat(), ex=ttl_seconds)
                return
            except Exception:
                pass
        self._fallback.record_heartbeat(worker_id, ttl_seconds=ttl_seconds)


_queue_backend: RedisJobQueueBackend | None = None


def get_job_queue_backend() -> RedisJobQueueBackend:
    global _queue_backend
    if _queue_backend is None:
        _queue_backend = RedisJobQueueBackend()
    return _queue_backend


def _job_to_response(job: BackgroundJobRecord, *, deduplicated: bool = False) -> BackgroundJobResponse:
    return BackgroundJobResponse(
        id=job.id,
        organization_id=job.organization_id,
        job_type=job.job_type,
        idempotency_key=job.idempotency_key,
        payload=json.loads(job.payload_json or "{}"),
        status=job.status,
        attempt_count=job.attempt_count,
        max_retries=job.max_retries,
        next_run_at=job.next_run_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        lease_expires_at=job.lease_expires_at,
        worker_id=job.worker_id,
        correlation_id=job.correlation_id,
        result=json.loads(job.result_json) if job.result_json else None,
        error_message=job.error_message,
        dlq_reason=job.dlq_reason,
        created_at=job.created_at,
        updated_at=job.updated_at,
        deduplicated=deduplicated,
    )


def enqueue_job(
    db: Session,
    *,
    organization_id: str,
    job_type: str,
    payload: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    max_retries: int = 3,
    actor: User | None = None,
    auto_commit: bool = True,
) -> BackgroundJobResponse:
    """Persistently enqueue a background task with idempotency deduplication."""
    if idempotency_key:
        existing = db.scalar(
            select(BackgroundJobRecord).where(
                BackgroundJobRecord.organization_id == organization_id,
                BackgroundJobRecord.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            return _job_to_response(existing, deduplicated=True)

    now = utc_now()
    job = BackgroundJobRecord(
        organization_id=organization_id,
        job_type=job_type,
        idempotency_key=idempotency_key,
        payload_json=json.dumps(payload or {}),
        status="queued",
        attempt_count=0,
        max_retries=max_retries,
        next_run_at=now,
        correlation_id=correlation_id_ctx.get(),
        requested_by_user_id=actor.id if actor else None,
    )
    db.add(job)
    db.flush()

    if actor is not None:
        record_audit_event(
            db,
            organization_id=organization_id,
            actor_user_id=actor.id,
            action="automation.job.enqueued",
            entity_type="background_job",
            entity_id=job.id,
            details={"job_type": job_type, "idempotency_key": idempotency_key},
        )
    if auto_commit:
        db.commit()
    else:
        db.flush()
    db.refresh(job)

    get_job_queue_backend().push(job.id)
    return _job_to_response(job, deduplicated=False)


def claim_next_job(
    db: Session,
    *,
    worker_id: str,
    organization_id: str | None = None,
    lease_seconds: int = 30,
) -> BackgroundJobRecord | None:
    """Pop the next due runnable job, acquire a distributed lock, and lease it."""
    backend = get_job_queue_backend()
    backend.record_heartbeat(worker_id)
    now = utc_now()

    candidate: BackgroundJobRecord | None = None
    # Try Redis/memory queue first, skipping stale/already claimed IDs
    for _ in range(10):
        popped_id = backend.pop()
        if not popped_id:
            break
        stmt = select(BackgroundJobRecord).where(BackgroundJobRecord.id == popped_id)
        if organization_id:
            stmt = stmt.where(BackgroundJobRecord.organization_id == organization_id)
        row = db.scalar(stmt)
        if row and row.status in {"queued", "retrying"}:
            due_at = _as_utc(row.next_run_at)
            if due_at is None or due_at <= now:
                candidate = row
                break
            # Re-push if still waiting backoff
            backend.push(row.id)

    # DB durability fallback in case worker restarted and queue list missed items
    if candidate is None:
        stmt = (
            select(BackgroundJobRecord)
            .where(
                BackgroundJobRecord.status.in_(["queued", "retrying"]),
                BackgroundJobRecord.next_run_at <= now,
            )
            .order_by(BackgroundJobRecord.next_run_at.asc(), BackgroundJobRecord.created_at.asc())
        )
        if organization_id:
            stmt = stmt.where(BackgroundJobRecord.organization_id == organization_id)
        candidate = db.scalar(stmt)

    if candidate is None:
        return None
    if not backend.acquire_lock(candidate.id, ttl_seconds=lease_seconds):
        return None

    candidate.status = "running"
    candidate.worker_id = worker_id
    candidate.started_at = now
    candidate.lease_expires_at = now + timedelta(seconds=lease_seconds)
    candidate.attempt_count += 1
    db.commit()
    db.refresh(candidate)
    return candidate


def mark_job_completed(
    db: Session, *, job: BackgroundJobRecord, result: dict[str, Any]
) -> BackgroundJobRecord:
    job.status = "completed"
    job.completed_at = utc_now()
    job.lease_expires_at = None
    job.result_json = json.dumps(result)
    job.error_message = None
    db.commit()
    db.refresh(job)
    get_job_queue_backend().release_lock(job.id)
    return job


def mark_job_failed(
    db: Session, *, job: BackgroundJobRecord, error_message: str
) -> BackgroundJobRecord:
    backend = get_job_queue_backend()
    now = utc_now()
    job.error_message = error_message[:2000]
    job.lease_expires_at = None

    if job.attempt_count <= job.max_retries:
        delay_seconds = min(300, (2 ** max(1, job.attempt_count)) * 5)
        job.status = "retrying"
        job.next_run_at = now + timedelta(seconds=delay_seconds)
    else:
        job.status = "dead_letter"
        job.completed_at = now
        job.dlq_reason = f"Exhausted max_retries ({job.max_retries}): {error_message[:500]}"
        backend.push_dlq(job.id)

    db.commit()
    db.refresh(job)
    backend.release_lock(job.id)
    return job


def recover_stale_jobs(db: Session, *, organization_id: str | None = None) -> int:
    """Recover jobs stuck in 'running' beyond lease expiration (worker crash recovery)."""
    now = utc_now()
    stmt = select(BackgroundJobRecord).where(
        BackgroundJobRecord.status == "running",
        BackgroundJobRecord.lease_expires_at < now,
    )
    if organization_id:
        stmt = stmt.where(BackgroundJobRecord.organization_id == organization_id)
    stale = db.scalars(stmt).all()
    backend = get_job_queue_backend()
    count = 0
    for job in stale:
        backend.release_lock(job.id)
        if job.attempt_count <= job.max_retries:
            job.status = "retrying"
            job.next_run_at = now
            job.lease_expires_at = None
            job.error_message = "Recovered after worker lease expiration"
            backend.push(job.id)
        else:
            job.status = "dead_letter"
            job.completed_at = now
            job.lease_expires_at = None
            job.dlq_reason = "Exhausted retries after worker lease expiration"
            backend.push_dlq(job.id)
        count += 1
    if count:
        db.commit()
    return count


def retry_dead_letter_job(
    db: Session, *, organization_id: str, actor: User, job_id: str
) -> BackgroundJobResponse:
    job = db.scalar(
        select(BackgroundJobRecord).where(
            BackgroundJobRecord.id == job_id,
            BackgroundJobRecord.organization_id == organization_id,
        )
    )
    if not job:
        raise NotFoundError("Background job not found")
    if job.status not in {"dead_letter", "retrying"}:
        raise ValidationDomainError(f"Job in status '{job.status}' cannot be manually retried")

    job.status = "queued"
    job.attempt_count = 0
    job.next_run_at = utc_now()
    job.completed_at = None
    job.lease_expires_at = None
    job.error_message = None
    job.dlq_reason = None
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="automation.job.retried",
        entity_type="background_job",
        entity_id=job.id,
        details={"job_type": job.job_type},
    )
    db.commit()
    db.refresh(job)
    get_job_queue_backend().push(job.id)
    return _job_to_response(job)


def get_job(db: Session, *, organization_id: str, job_id: str) -> BackgroundJobResponse:
    job = db.scalar(
        select(BackgroundJobRecord).where(
            BackgroundJobRecord.id == job_id,
            BackgroundJobRecord.organization_id == organization_id,
        )
    )
    if not job:
        raise NotFoundError("Background job not found")
    return _job_to_response(job)


def list_jobs(
    db: Session,
    *,
    organization_id: str,
    status_filter: str | None = None,
    job_type: str | None = None,
) -> list[BackgroundJobResponse]:
    stmt = select(BackgroundJobRecord).where(BackgroundJobRecord.organization_id == organization_id)
    if status_filter:
        stmt = stmt.where(BackgroundJobRecord.status == status_filter)
    if job_type:
        stmt = stmt.where(BackgroundJobRecord.job_type == job_type)
    rows = db.scalars(stmt.order_by(BackgroundJobRecord.created_at.desc()).limit(100)).all()
    return [_job_to_response(r) for r in rows]


def get_queue_summary(db: Session, *, organization_id: str) -> JobQueueSummary:
    counts = dict(
        db.execute(
            select(BackgroundJobRecord.status, func.count(BackgroundJobRecord.id))
            .where(BackgroundJobRecord.organization_id == organization_id)
            .group_by(BackgroundJobRecord.status)
        ).all()
    )
    return JobQueueSummary(
        backend=get_job_queue_backend().backend_name,
        queued_count=int(counts.get("queued", 0)),
        running_count=int(counts.get("running", 0)),
        retrying_count=int(counts.get("retrying", 0)),
        completed_count=int(counts.get("completed", 0)),
        dead_letter_count=int(counts.get("dead_letter", 0)),
    )
