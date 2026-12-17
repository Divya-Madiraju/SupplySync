"""Tests for Fleet & Driver Assignments, Conflict Prevention, and Utilization (PR #15)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Assign Org",
            "organization_slug": "assign-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@assign.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_fleet_assignment_prevents_double_booking_and_tracks_utilization(client: TestClient) -> None:
    headers = _auth_headers(client)

    v1 = client.post(
        "/api/v1/fleet/vehicles",
        headers=headers,
        json={
            "registration_number": "TX-101",
            "make": "Volvo",
            "model": "VNL",
            "capacity_weight_kg": "18000",
            "capacity_volume_cbm": "80",
        },
    ).json()
    d1 = client.post(
        "/api/v1/fleet/drivers",
        headers=headers,
        json={
            "employee_code": "D-01",
            "full_name": "Elena Rostova",
            "license_number": "TXDL9001",
            "license_expiry_date": (date.today() + timedelta(days=365)).isoformat(),
        },
    ).json()
    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"origin_name": "Houston", "destination_name": "Austin"},
    ).json()

    # Assign vehicle & driver
    a1 = client.post(
        "/api/v1/fleet/assignments",
        headers=headers,
        json={"vehicle_id": v1["id"], "driver_id": d1["id"], "shipment_id": shp["id"]},
    )
    assert a1.status_code == 201

    # Double-booking rejected
    dup = client.post(
        "/api/v1/fleet/assignments",
        headers=headers,
        json={"vehicle_id": v1["id"], "driver_id": d1["id"]},
    )
    assert dup.status_code == 422

    util = client.get("/api/v1/fleet/utilization", headers=headers).json()
    assert util["assigned_vehicles"] == 1
    assert util["utilization_pct"] == 100.0

    # Complete assignment releases vehicle and driver
    done = client.post(f"/api/v1/fleet/assignments/{a1.json()['id']}/complete", headers=headers)
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    util_after = client.get("/api/v1/fleet/utilization", headers=headers).json()
    assert util_after["available_vehicles"] == 1
    assert util_after["available_drivers"] == 1
