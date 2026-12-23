"""Tests for Configurable Alert Rules Foundation & RBAC (PR #77)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Monitor Org",
            "organization_slug": "monitor-org",
            "admin_full_name": "Ops Monitor",
            "admin_email": "ops@monitor.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_alert_rules_crud_validation_and_metrics_catalog(client: TestClient) -> None:
    headers = _auth_headers(client)

    cat_res = client.get("/api/v1/monitoring/metrics-catalog", headers=headers)
    assert cat_res.status_code == 200
    assert "inventory" in cat_res.json()
    assert "finance" in cat_res.json()

    # Create valid inventory rule
    create_res = client.post(
        "/api/v1/monitoring/rules",
        headers=headers,
        json={
            "name": "Critical Low Stock Threshold",
            "domain": "inventory",
            "metric_key": "quantity_on_hand",
            "operator": "lte",
            "threshold_value": 15.0,
            "severity": "critical",
            "cooldown_minutes": 30,
            "channels": ["in_app", "webhook"],
        },
    )
    assert create_res.status_code == 201, create_res.text
    rule = create_res.json()
    assert rule["severity"] == "critical"
    assert rule["channels"] == ["in_app", "webhook"]

    # Reject invalid metric key for domain
    bad_res = client.post(
        "/api/v1/monitoring/rules",
        headers=headers,
        json={
            "name": "Bad Metric",
            "domain": "inventory",
            "metric_key": "nonexistent_metric",
            "operator": "gt",
            "threshold_value": 5.0,
        },
    )
    assert bad_res.status_code == 422

    # List & update rule
    list_res = client.get("/api/v1/monitoring/rules?domain=inventory", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    patch_res = client.patch(
        f"/api/v1/monitoring/rules/{rule['id']}",
        headers=headers,
        json={"is_enabled": False, "threshold_value": 10.0},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_enabled"] is False
    assert patch_res.json()["threshold_value"] == 10.0

    del_res = client.delete(f"/api/v1/monitoring/rules/{rule['id']}", headers=headers)
    assert del_res.status_code == 204
    assert client.get("/api/v1/monitoring/rules", headers=headers).json() == []
