"""Tests for Inventory, Shipment & Quality Alert Rule Evaluators and Cooldown Dedup (PR #78)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Eval Ops Org",
            "organization_slug": "eval-ops-org",
            "admin_full_name": "Ops Lead",
            "admin_email": "ops@eval.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_inventory_and_shipment_alert_evaluators_and_cooldown(client: TestClient) -> None:
    headers = _auth_headers(client)

    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-EV-1", "name": "Ops Warehouse", "region": "East"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-EV-1", "name": "Critical Sensor"},
    ).json()
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"warehouse_id": wh["id"], "product_id": prod["id"], "quantity_delta": 5, "movement_type": "receipt"},
    )

    ship = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"origin_name": "Port A", "destination_name": "Plant B", "carrier_name": "FastFreight"},
    ).json()
    client.post(
        f"/api/v1/shipments/{ship['id']}/tracking-events",
        headers=headers,
        json={"event_type": "delay_reported", "location_name": "Hub Gate", "delay_minutes": 180},
    )

    # Configure rules
    client.post(
        "/api/v1/monitoring/rules",
        headers=headers,
        json={
            "name": "Low Stock <= 10",
            "domain": "inventory",
            "metric_key": "quantity_on_hand",
            "operator": "lte",
            "threshold_value": 10.0,
            "severity": "critical",
            "cooldown_minutes": 60,
        },
    )
    client.post(
        "/api/v1/monitoring/rules",
        headers=headers,
        json={
            "name": "Delay Minutes >= 120",
            "domain": "shipment",
            "metric_key": "delay_minutes",
            "operator": "gte",
            "threshold_value": 120.0,
            "severity": "high",
            "cooldown_minutes": 60,
        },
    )

    eval_res = client.post("/api/v1/monitoring/evaluate", headers=headers)
    assert eval_res.status_code == 200
    body = eval_res.json()
    assert body["rules_evaluated"] == 2
    assert body["events_triggered"] == 2
    assert body["suppressed_by_cooldown"] == 0
    assert {e["domain"] for e in body["events"]} == {"inventory", "shipment"}

    # Re-evaluating immediately within cooldown window suppresses duplicate triggers
    eval_again = client.post("/api/v1/monitoring/evaluate", headers=headers)
    assert eval_again.status_code == 200
    assert eval_again.json()["events_triggered"] == 0
    assert eval_again.json()["suppressed_by_cooldown"] == 2
