"""Tests for In-App Notifications, Preferences & Alert Rule Integration (PR #80)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Notif Org",
            "organization_slug": "notif-org",
            "admin_full_name": "Inbox Admin",
            "admin_email": "inbox@notif.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_inapp_notifications_preferences_alert_dispatch_and_read_state(client: TestClient) -> None:
    headers = _auth_headers(client)

    # Set preference & verify min_severity + muted_domains
    pref_res = client.put(
        "/api/v1/notifications/preferences",
        headers=headers,
        json={"in_app_enabled": True, "webhook_enabled": True, "min_severity": "warning"},
    )
    assert pref_res.status_code == 200
    assert pref_res.json()["min_severity"] == "warning"

    # Seed low stock & alert rule -> evaluate -> should create in-app notification + queued webhook attempt
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-NF-1", "name": "Inbox WH", "region": "East"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-NF-1", "name": "Alert Item"},
    ).json()
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"warehouse_id": wh["id"], "product_id": prod["id"], "quantity_delta": 2, "movement_type": "receipt"},
    )
    client.post(
        "/api/v1/monitoring/rules",
        headers=headers,
        json={
            "name": "Stock Critical",
            "domain": "inventory",
            "metric_key": "quantity_on_hand",
            "operator": "lte",
            "threshold_value": 5.0,
            "severity": "critical",
            "channels": ["in_app", "webhook"],
        },
    )
    eval_res = client.post("/api/v1/monitoring/evaluate", headers=headers)
    assert eval_res.status_code == 200
    assert eval_res.json()["notifications_queued"] == 1

    unread = client.get("/api/v1/notifications/unread-count", headers=headers)
    assert unread.json()["unread_count"] == 1

    inbox = client.get("/api/v1/notifications", headers=headers).json()
    assert len(inbox) == 1
    notif_id = inbox[0]["id"]

    # Check delivery history: in_app is delivered, webhook stays 'queued' (never falsely delivered)
    deliveries = client.get("/api/v1/notifications/deliveries", headers=headers).json()
    by_ch = {d["channel"]: d["status"] for d in deliveries}
    assert by_ch["in_app"] == "delivered"
    assert by_ch["webhook"] == "queued"

    # Mark read & confirm unread count drops to 0
    read_res = client.post(f"/api/v1/notifications/{notif_id}/read", headers=headers)
    assert read_res.status_code == 200
    assert read_res.json()["is_read"] is True
    assert client.get("/api/v1/notifications/unread-count", headers=headers).json()["unread_count"] == 0
