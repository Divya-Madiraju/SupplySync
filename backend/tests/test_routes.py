"""Tests for Multi-Stop Route Planning, Distance/Duration Estimation & Capacity Constraints (PR #16)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Route Org",
            "organization_slug": "route-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@route.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_route_creation_haversine_estimates_and_capacity_check(client: TestClient) -> None:
    headers = _auth_headers(client)

    veh = client.post(
        "/api/v1/fleet/vehicles",
        headers=headers,
        json={
            "registration_number": "RT-500",
            "make": "Kenworth",
            "model": "T680",
            "capacity_weight_kg": "5000.00",
            "capacity_volume_cbm": "45.00",
        },
    ).json()

    # Exceeding vehicle capacity is rejected
    over_cap = client.post(
        "/api/v1/routes",
        headers=headers,
        json={
            "route_code": "R-OVER",
            "name": "Overweight Corridor",
            "vehicle_id": veh["id"],
            "origin_name": "Newark Hub",
            "origin_lat": 40.7357,
            "origin_lng": -74.1724,
            "destination_name": "Boston DC",
            "destination_lat": 42.3601,
            "destination_lng": -71.0589,
            "stops": [
                {
                    "location_name": "Hartford Stop",
                    "latitude": 41.7658,
                    "longitude": -72.6734,
                    "demand_weight_kg": "6000.00",
                }
            ],
        },
    )
    assert over_cap.status_code == 422

    # Valid multi-stop route computes Haversine road estimate & flags is_estimated_only=True
    route = client.post(
        "/api/v1/routes",
        headers=headers,
        json={
            "route_code": "rt-ne-01",
            "name": "Northeast Corridor",
            "vehicle_id": veh["id"],
            "origin_name": "Newark Hub",
            "origin_lat": 40.7357,
            "origin_lng": -74.1724,
            "destination_name": "Boston DC",
            "destination_lat": 42.3601,
            "destination_lng": -71.0589,
            "rate_per_km": "2.00",
            "stops": [
                {
                    "location_name": "New Haven",
                    "latitude": 41.3083,
                    "longitude": -72.9279,
                    "demand_weight_kg": "1500.00",
                    "service_duration_minutes": 25,
                },
                {
                    "location_name": "Providence",
                    "latitude": 41.8240,
                    "longitude": -71.4128,
                    "demand_weight_kg": "2000.00",
                    "service_duration_minutes": 20,
                },
            ],
        },
    )
    assert route.status_code == 201
    body = route.json()
    assert body["route_code"] == "RT-NE-01"
    assert body["is_estimated_only"] is True
    assert float(body["total_distance_km"]) > 300.0
    assert body["estimated_duration_minutes"] > 200
    assert float(body["estimated_cost"]) == float(body["total_distance_km"]) * 2.0
