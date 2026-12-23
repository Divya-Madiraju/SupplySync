"""Tests for Scheduled Report Compilation, CSV Export & Due-Schedule Enqueueing (PR #89)."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.models.automation import ScheduledReportConfig


def test_scheduled_report_manual_run_csv_export_and_due_worker(
    client: TestClient, db_session: Session
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Export Org",
            "organization_slug": "export-org",
            "admin_full_name": "Export Admin",
            "admin_email": "exportadmin@example.com",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Create executive KPI scheduled report
    rep = client.post(
        "/api/v1/automation/reports",
        headers=headers,
        json={
            "name": "Daily Executive Summary",
            "report_type": "executive_kpi",
            "cadence": "daily",
            "delivery_channels": ["in_app"],
        },
    )
    assert rep.status_code == 201
    rep_id = rep.json()["id"]

    # Manual immediate execution compiles live KPI metrics + CSV + in-app notification
    run_res = client.post(f"/api/v1/automation/reports/{rep_id}/run", headers=headers)
    assert run_res.status_code == 200
    run_data = run_res.json()
    assert run_data["status"] == "completed"
    assert run_data["triggered_by"] == "manual"
    assert run_data["row_count"] > 0
    assert "total_suppliers" in run_data["summary"]

    # CSV export download returns valid CSV
    csv_res = client.get(
        f"/api/v1/automation/reports/runs/{run_data['id']}/export", headers=headers
    )
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Metric,Value" in csv_res.text

    # In-app notification created on report completion
    inbox = client.get("/api/v1/notifications", headers=headers)
    assert inbox.status_code == 200
    assert any("Daily Executive Summary" in item["title"] for item in inbox.json())

    # Simulate due schedule -> idempotent enqueue -> worker tick execution
    cfg_row = db_session.get(ScheduledReportConfig, rep_id)
    assert cfg_row is not None
    cfg_row.next_run_at = utc_now() - timedelta(minutes=5)
    db_session.commit()

    due1 = client.post("/api/v1/automation/reports/run-due", headers=headers)
    due2 = client.post("/api/v1/automation/reports/run-due", headers=headers)
    assert due1.status_code == 200 and len(due1.json()) == 1
    assert due1.json()[0]["deduplicated"] is False
    assert due2.json()[0]["deduplicated"] is True

    tick = client.post("/api/v1/automation/jobs/process", headers=headers)
    assert tick.status_code == 200
    assert tick.json()["completed_count"] == 1

    runs_list = client.get(
        f"/api/v1/automation/reports/runs?report_config_id={rep_id}", headers=headers
    ).json()
    assert len(runs_list) == 2
    assert runs_list[0]["triggered_by"] == "schedule"
