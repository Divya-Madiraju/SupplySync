"""Tests for Background Worker Handlers, Correlation Propagation, Retries & API (PR #87)."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.models.automation import BackgroundJobRecord
from app.services.worker_service import register_job_handler


def test_worker_executes_alert_rules_and_handles_dlq_retry_via_api(
    client: TestClient, db_session: Session
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Worker Org",
            "organization_slug": "worker-org",
            "admin_full_name": "Worker Admin",
            "admin_email": "wadmin@example.com",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Enqueue an alert-rules evaluation job
    j1 = client.post(
        "/api/v1/automation/jobs",
        headers=headers,
        json={
            "job_type": "evaluate_alert_rules",
            "payload": {"dispatch_notifications": True},
            "idempotency_key": "tick-alert-eval-1",
            "max_retries": 2,
        },
    )
    assert j1.status_code == 201
    job1_id = j1.json()["id"]

    # Enqueue an email dispatch job (no SMTP configured -> runs cleanly with honest skipped/0 count)
    j2 = client.post(
        "/api/v1/automation/jobs",
        headers=headers,
        json={"job_type": "dispatch_emails", "payload": {}, "max_retries": 1},
    )
    assert j2.status_code == 201

    # Trigger worker processing tick
    tick = client.post("/api/v1/automation/jobs/process?max_jobs=10", headers=headers)
    assert tick.status_code == 200
    assert tick.json()["processed_count"] == 2
    assert tick.json()["completed_count"] == 2

    detail1 = client.get(f"/api/v1/automation/jobs/{job1_id}", headers=headers)
    assert detail1.status_code == 200
    assert detail1.json()["status"] == "completed"
    assert detail1.json()["result"]["rules_evaluated"] == 0

    # Verify failing handler escalates to dead_letter and recovers after manual retry
    attempts = {"count": 0}

    def _flaky_handler(_db: Session, _org_id: str, _payload: dict) -> dict:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("Simulated SMTP/Webhook outage")
        return {"recovered": True}

    register_job_handler("dispatch_webhooks", _flaky_handler)
    try:
        j3 = client.post(
            "/api/v1/automation/jobs",
            headers=headers,
            json={"job_type": "dispatch_webhooks", "payload": {}, "max_retries": 0},
        ).json()
        fail_tick = client.post("/api/v1/automation/jobs/process", headers=headers)
        assert fail_tick.status_code == 200
        assert fail_tick.json()["dead_letter_count"] == 1

        dlq_detail = client.get(f"/api/v1/automation/jobs/{j3['id']}", headers=headers).json()
        assert dlq_detail["status"] == "dead_letter"
        assert "Simulated SMTP/Webhook outage" in dlq_detail["dlq_reason"]

        retry_res = client.post(f"/api/v1/automation/jobs/{j3['id']}/retry", headers=headers)
        assert retry_res.status_code == 200
        assert retry_res.json()["status"] == "queued"

        recover_tick = client.post("/api/v1/automation/jobs/process", headers=headers)
        assert recover_tick.json()["completed_count"] == 1
        final_detail = client.get(f"/api/v1/automation/jobs/{j3['id']}", headers=headers).json()
        assert final_detail["status"] == "completed"
        assert final_detail["result"] == {"recovered": True}
    finally:
        # Restore real webhook handler so subsequent tests aren't mutated
        from app.services.worker_service import _handle_dispatch_webhooks

        register_job_handler("dispatch_webhooks", _handle_dispatch_webhooks)
