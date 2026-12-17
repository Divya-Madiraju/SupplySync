"""Tests for Vehicle Types, Vehicles, Maintenance, Fuel Logs, and Operating Costs (PR #13)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Fleet Org",
            "organization_slug": "fleet-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@fleet.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_vehicle_maintenance_fuel_and_operating_costs(client: TestClient) -> None:
    headers = _auth_headers(client)

    vt = client.post(
        "/api/v1/fleet/vehicle-types",
        headers=headers,
        json={
            "code": "reefer-53",
            "name": "53ft Refrigerated Trailer",
            "max_payload_kg": "20000.00",
            "max_volume_cbm": "95.00",
            "fuel_type": "diesel",
            "refrigerated": True,
        },
    )
    assert vt.status_code == 201

    veh = client.post(
        "/api/v1/fleet/vehicles",
        headers=headers,
        json={
            "vehicle_type_id": vt.json()["id"],
            "registration_number": "il-90210",
            "make": "Freightliner",
            "model": "Cascadia",
            "year": 2025,
            "capacity_weight_kg": "20000.00",
            "capacity_volume_cbm": "95.00",
            "odometer_km": 10000,
        },
    )
    assert veh.status_code == 201
    v_id = veh.json()["id"]
    assert veh.json()["registration_number"] == "IL-90210"

    # Maintenance in_progress puts vehicle into maintenance status
    m = client.post(
        f"/api/v1/fleet/vehicles/{v_id}/maintenance",
        headers=headers,
        json={
            "maintenance_type": "preventive",
            "service_date": "2026-12-17",
            "odometer_km": 10200,
            "cost": "650.00",
            "status": "in_progress",
        },
    )
    assert m.status_code == 201
    assert client.get(f"/api/v1/fleet/vehicles/{v_id}", headers=headers).json()["status"] == "maintenance"

    # Fuel log calculates km/liter efficiency
    fuel = client.post(
        f"/api/v1/fleet/vehicles/{v_id}/fuel",
        headers=headers,
        json={
            "fuel_date": "2026-12-17",
            "liters": "200.00",
            "total_cost": "320.00",
            "odometer_km": 10800,
            "station_name": "Pilot Travel Center",
        },
    )
    assert fuel.status_code == 201
    assert fuel.json()["efficiency_km_per_liter"] == "3.00"

    costs = client.get(f"/api/v1/fleet/vehicles/{v_id}/costs", headers=headers).json()
    assert costs["total_maintenance_cost"] == "650.00"
    assert costs["total_fuel_cost"] == "320.00"
    assert costs["total_operating_cost"] == "970.00"
