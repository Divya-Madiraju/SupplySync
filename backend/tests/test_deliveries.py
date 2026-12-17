"""Tests for Delivery Scheduling, Driver Assignment, Partial Delivery, and Rescheduling (PR #18)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Delivery Org",
            "organization_slug": "deliv-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@deliv.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_delivery_assignment_partial_reschedule_and_notification(client: TestClient) -> None:
    headers = _auth_headers(client)

    drv = client.post(
        "/api/v1/fleet/drivers",
        headers=headers,
        json={
            "employee_code": "DLV-D1",
            "full_name": "Samira Patel",
            "license_number": "DL-445566",
            "license_expiry_date": (date.today() + timedelta(days=200)).isoformat(),
        },
    ).json()

    dlv = client.post(
        "/api/v1/deliveries",
        headers=headers,
        json={
            "recipient_name": "Midwest Hospital",
            "recipient_email": "receiving@hospital.org",
            "delivery_address": "400 Medical Pkwy",
            "city": "Chicago",
            "scheduled_date": "2026-12-20",
            "total_units": 10,
        },
    )
    assert dlv.status_code == 201
    d_id = dlv.json()["id"]

    # Assign driver
    assigned = client.post(
        f"/api/v1/deliveries/{d_id}/assign",
        headers=headers,
        json={"driver_id": drv["id"]},
    )
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "assigned"

    # Partial delivery (6 of 10)
    partial = client.patch(
        f"/api/v1/deliveries/{d_id}/status",
        headers=headers,
        json={"status": "delivered", "delivered_units": 6},
    )
    assert partial.status_code == 200
    assert partial.json()["status"] == "partially_delivered"

    # Reschedule remaining delivery & notify customer
    resched = client.post(
        f"/api/v1/deliveries/{d_id}/reschedule",
        headers=headers,
        json={"new_date": "2026-12-22", "reason": "Dock closed early"},
    )
    assert resched.status_code == 200
    assert resched.json()["status"] == "rescheduled"

    notified = client.post(f"/api/v1/deliveries/{d_id}/notify", headers=headers)
    assert notified.status_code == 200
    assert notified.json()["customer_notified_at"] is not None
