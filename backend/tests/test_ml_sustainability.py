"""Tests for Supply Chain Carbon & Sustainability Intelligence (PR #72)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "GreenChain Org",
            "organization_slug": "greenchain-org",
            "admin_full_name": "ESG Director",
            "admin_email": "esg@greenchain.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_sustainability_emissions_estimation_methodology_and_supplier_scoring(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup_res = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-ESG-1", "name": "EcoPackaging Ltd"},
    )
    assert sup_res.status_code == 201, sup_res.text
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-ESG-1", "name": "Solar Hub", "region": "West", "total_capacity_units": 5000},
    ).json()

    client.post(
        "/api/v1/routes",
        headers=headers,
        json={
            "route_code": "RT-ESG-1",
            "name": "Regional Electric Freight",
            "origin_name": "Port of Oakland",
            "origin_lat": 37.8,
            "origin_lng": -122.3,
            "destination_name": "Sacramento DC",
            "destination_lat": 38.58,
            "destination_lng": -121.49,
            "total_distance_km": 140.0,
        },
    )

    client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "origin_name": "Port of Oakland",
            "destination_name": "Sacramento DC",
            "carrier_name": "GreenHaul",
            "total_weight_kg": 4000.0,
        },
    )

    res = client.post(
        "/api/v1/intelligence/sustainability",
        headers=headers,
        json={
            "report_name": "Q4 Scope 1-3 Footprint",
            "warehouse_energy_imports": [{"warehouse_id": wh["id"], "imported_kwh": 2500.0}],
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["report_name"] == "Q4 Scope 1-3 Footprint"
    assert body["transport_co2e_kg"] > 0.0
    assert body["warehouse_co2e_kg"] == 965.0  # 2500 * 0.386
    assert body["total_co2e_kg"] > 965.0
    assert "DEFRA/EPA" in body["methodology_disclosure"]
    assert body["warehouse_emissions"][0]["data_source"] == "imported_meter_kwh"
    assert len(body["route_comparisons"]) == 1
    assert len(body["supplier_scores"]) == 1

    list_res = client.get("/api/v1/intelligence/sustainability", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
