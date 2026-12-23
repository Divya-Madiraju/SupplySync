"""Tests for Scheduled Report Config CRUD, Cadence Validation & Tenant Isolation (PR #88)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_scheduled_reports_crud_and_tenant_isolation(client: TestClient) -> None:
    r1 = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Reports Alpha",
            "organization_slug": "reports-alpha",
            "admin_full_name": "Alpha Admin",
            "admin_email": "alpha-rep@example.com",
            "admin_password": "Password123!",
        },
    )
    assert r1.status_code == 201
    h1 = {"Authorization": f"Bearer {r1.json()['access_token']}"}

    r2 = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Reports Beta",
            "organization_slug": "reports-beta",
            "admin_full_name": "Beta Admin",
            "admin_email": "beta-rep@example.com",
            "admin_password": "Password123!",
        },
    )
    assert r2.status_code == 201
    h2 = {"Authorization": f"Bearer {r2.json()['access_token']}"}

    created = client.post(
        "/api/v1/automation/reports",
        headers=h1,
        json={
            "name": "Weekly Executive KPI",
            "report_type": "executive_kpi",
            "cadence": "weekly",
            "delivery_channels": ["in_app", "email"],
            "recipients": ["ops@alpha.example"],
        },
    )
    assert created.status_code == 201
    rep_id = created.json()["id"]
    assert created.json()["cadence"] == "weekly"

    # Cross-tenant isolation check
    assert len(client.get("/api/v1/automation/reports", headers=h2).json()) == 0
    assert (
        client.patch(
            f"/api/v1/automation/reports/{rep_id}",
            headers=h2,
            json={"is_active": False},
        ).status_code
        == 404
    )

    updated = client.patch(
        f"/api/v1/automation/reports/{rep_id}",
        headers=h1,
        json={"cadence": "monthly", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["cadence"] == "monthly"
    assert updated.json()["is_active"] is False

    runs = client.get("/api/v1/automation/reports/runs", headers=h1)
    assert runs.status_code == 200
    assert runs.json() == []

    assert client.delete(f"/api/v1/automation/reports/{rep_id}", headers=h1).status_code == 204
    assert client.get("/api/v1/automation/reports", headers=h1).json() == []
