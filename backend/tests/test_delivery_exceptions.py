"""Tests for Delivery Exceptions, Auto-Reschedule, Resolution, and Delivery Performance (PR #20)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "DlvExc Org",
            "organization_slug": "dlvexc-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@dlvexc.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_delivery_exceptions_and_performance_summary(client: TestClient) -> None:
    headers = _auth_headers(client)

    d1 = client.post(
        "/api/v1/deliveries",
        headers=headers,
        json={
            "recipient_name": "Recipient One",
            "delivery_address": "10 Main St",
            "scheduled_date": "2026-12-20",
        },
    ).json()
    d2 = client.post(
        "/api/v1/deliveries",
        headers=headers,
        json={
            "recipient_name": "Recipient Two",
            "delivery_address": "20 Oak Ave",
            "scheduled_date": "2026-12-20",
        },
    ).json()

    # Report exception with auto-reschedule on d1
    exc = client.post(
        f"/api/v1/deliveries/{d1['id']}/exceptions",
        headers=headers,
        json={
            "exception_type": "recipient_unavailable",
            "severity": "medium",
            "description": "Loading dock locked on arrival",
            "reschedule_date": "2026-12-22",
        },
    )
    assert exc.status_code == 201
    assert exc.json()["auto_rescheduled"] is True
    assert client.get(f"/api/v1/deliveries/{d1['id']}", headers=headers).json()["status"] == "rescheduled"

    # Deliver d2
    client.post(
        f"/api/v1/deliveries/{d2['id']}/pod",
        headers=headers,
        json={"signed_by_name": "Recipient Two"},
    )

    perf = client.get("/api/v1/deliveries/performance", headers=headers).json()
    assert perf["total_deliveries"] == 2
    assert perf["delivered_count"] == 1
    assert perf["rescheduled_count"] == 1
    assert perf["open_exceptions"] == 1
    assert perf["completion_rate_pct"] == 50.0

    # Resolve exception
    resolved = client.patch(
        f"/api/v1/deliveries/exceptions/{exc.json()['id']}/resolve",
        headers=headers,
        json={"resolution_notes": "Confirmed morning dock window with recipient"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
