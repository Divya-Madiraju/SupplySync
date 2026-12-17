"""Tests for Route Optimization (Nearest-Neighbor + 2-opt) and Route Comparison (PR #17)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Opt Org",
            "organization_slug": "opt-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@opt.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_route_optimization_resequences_zigzag_stops_and_saves_distance(client: TestClient) -> None:
    headers = _auth_headers(client)

    # Deliberately zig-zagged stop sequence: Newark -> Boston -> New Haven -> Providence -> Portland
    route = client.post(
        "/api/v1/routes",
        headers=headers,
        json={
            "route_code": "ZIGZAG-01",
            "name": "Scrambled Northeast Route",
            "origin_name": "Newark Hub",
            "origin_lat": 40.7357,
            "origin_lng": -74.1724,
            "destination_name": "Portland Terminal",
            "destination_lat": 43.6591,
            "destination_lng": -70.2568,
            "rate_per_km": "2.00",
            "stops": [
                {"location_name": "Boston", "latitude": 42.3601, "longitude": -71.0589},
                {"location_name": "New Haven", "latitude": 41.3083, "longitude": -72.9279},
                {"location_name": "Providence", "latitude": 41.8240, "longitude": -71.4128},
            ],
        },
    ).json()

    opt = client.post(f"/api/v1/routes/{route['id']}/optimize", headers=headers)
    assert opt.status_code == 200
    body = opt.json()
    assert float(body["distance_saved_km"]) > 100.0
    assert body["improvement_pct"] > 10.0
    assert body["route"]["is_optimized"] is True
    assert body["is_estimated_only"] is True
    ordered_names = [s["location_name"] for s in body["route"]["stops"]]
    assert ordered_names == ["New Haven", "Providence", "Boston"]

    comp = client.get(f"/api/v1/routes/compare?ids={route['id']}", headers=headers)
    assert comp.status_code == 200
    assert comp.json()[0]["is_optimized"] is True
