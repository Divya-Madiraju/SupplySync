"""Tests for Redis/Fallback Job Queue Idempotency, Retry Backoff, Lease Recovery & DLQ (PR #86)."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.models.auth import User
from app.models.automation import BackgroundJobRecord
from app.services.job_queue_service import (
    claim_next_job,
    enqueue_job,
    get_queue_summary,
    mark_job_completed,
    mark_job_failed,
    recover_stale_jobs,
    retry_dead_letter_job,
)


def test_job_queue_idempotency_dlq_and_lease_recovery(
    client: TestClient, db_session: Session
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Queue Org",
            "organization_slug": "queue-org",
            "admin_full_name": "Queue Admin",
            "admin_email": "qadmin@example.com",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    org_id = reg.json()["organization"]["id"]
    admin = db_session.query(User).filter(User.email == "qadmin@example.com").one()

    # 1. Idempotency key deduplicates enqueue attempts
    first = enqueue_job(
        db_session,
        organization_id=org_id,
        job_type="evaluate_alert_rules",
        payload={"scope": "all"},
        idempotency_key="alert-eval-2026-12-23",
        max_retries=1,
        actor=admin,
    )
    second = enqueue_job(
        db_session,
        organization_id=org_id,
        job_type="evaluate_alert_rules",
        payload={"scope": "all"},
        idempotency_key="alert-eval-2026-12-23",
        max_retries=1,
        actor=admin,
    )
    assert first.deduplicated is False
    assert second.deduplicated is True
    assert second.id == first.id

    # 2. Claim -> fail -> retry backoff -> exhaust -> dead_letter -> manual retry -> complete
    claimed1 = claim_next_job(db_session, worker_id="worker-a", organization_id=org_id)
    assert claimed1 is not None and claimed1.id == first.id
    assert claimed1.attempt_count == 1

    failed1 = mark_job_failed(db_session, job=claimed1, error_message="Transient timeout")
    assert failed1.status == "retrying"

    # Make due immediately for deterministic test
    failed1.next_run_at = utc_now() - timedelta(seconds=1)
    db_session.commit()

    claimed2 = claim_next_job(db_session, worker_id="worker-b", organization_id=org_id)
    assert claimed2 is not None and claimed2.attempt_count == 2
    failed2 = mark_job_failed(db_session, job=claimed2, error_message="Fatal upstream error")
    assert failed2.status == "dead_letter"
    assert failed2.dlq_reason is not None

    # Manual retry restores queued -> claim -> complete
    retried = retry_dead_letter_job(db_session, organization_id=org_id, actor=admin, job_id=first.id)
    assert retried.status == "queued" and retried.attempt_count == 0
    claimed3 = claim_next_job(db_session, worker_id="worker-c", organization_id=org_id)
    assert claimed3 is not None
    done = mark_job_completed(db_session, job=claimed3, result={"evaluated_rules": 4})
    assert done.status == "completed"

    # 3. Stale lease crash recovery
    stale_job = enqueue_job(
        db_session,
        organization_id=org_id,
        job_type="dispatch_webhooks",
        payload={"batch": 1},
        max_retries=2,
        actor=admin,
    )
    leased = claim_next_job(db_session, worker_id="dead-worker", organization_id=org_id, lease_seconds=5)
    assert leased is not None
    leased_row = db_session.get(BackgroundJobRecord, stale_job.id)
    assert leased_row is not None
    leased_row.lease_expires_at = utc_now() - timedelta(seconds=10)
    db_session.commit()

    recovered = recover_stale_jobs(db_session, organization_id=org_id)
    assert recovered == 1
    db_session.refresh(leased_row)
    assert leased_row.status == "retrying"

    summary = get_queue_summary(db_session, organization_id=org_id)
    assert summary.completed_count == 1
    assert summary.retrying_count == 1
    assert summary.backend in {"redis", "memory"}
