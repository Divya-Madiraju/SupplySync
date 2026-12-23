"""Tests for Operational Telemetry, Correlation IDs, and Prometheus Metrics (PR #90)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_observability_summary_and_prometheus_metrics(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Telemetry Org",
            "organization_slug": "telemetry-org",
            "admin_full_name": "Telemetry Admin",
            "admin_email": "obsadmin@example.com",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    headers = {
        "Authorization": f"Bearer {reg.json()['access_token']}",
        "X-Correlation-ID": "corr-obs-trace-001",
    }

    # Create active scheduled report & workflow & background job
    client.post(
        "/api/v1/automation/reports",
        headers=headers,
        json={
            "name": "KPI Telemetry Digest",
            "report_type": "executive_kpi",
            "cadence": "daily",
        },
    )
    client.post(
        "/api/v1/automation/jobs",
        headers=headers,
        json={"job_type": "evaluate_alert_rules", "payload": {}},
    )
    client.post("/api/v1/automation/jobs/process", headers=headers)

    obs = client.get("/api/v1/automation/observability", headers=headers)
    assert obs.status_code == 200
    assert obs.headers.get("X-Correlation-ID") == "corr-obs-trace-001"
    body = obs.json()
    assert body["correlation_id"] == "corr-obs-trace-001"
    assert body["jobs_by_status"]["completed"] == 1
    assert body["scheduled_reports_active"] == 1
    assert "corr-obs-trace-001" in body["recent_correlation_ids"]

    prom = client.get("/api/v1/metrics", headers=headers)
    assert prom.status_code == 200
    assert "supplysync_background_jobs_total" in prom.text
    assert "supplysync_scheduled_reports_active_total" in prom.text
