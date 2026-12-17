"""Tests for Distribution Network Zones, Hub Capacity, Inter-DC Transfers, and Analytics (PR #59)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Network Org",
            "organization_slug": "network-org",
            "admin_full_name": "Network Planner",
            "admin_email": "planner@network.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_distribution_network_zones_centers_and_inter_dc_dispatch(
    client: TestClient,
) -> None:
    headers = _auth_headers(client)

    z = client.post(
        "/api/v1/network/zones",
        headers=headers,
        json={
            "zone_code": "NA-EAST",
            "name": "North America East Corridor",
            "region": "North America",
            "countries_csv": "US,CA",
            "target_sla_hours": 24,
        },
    )
    assert z.status_code == 201
    zone_id = z.json()["id"]

    wh1 = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-NE1", "name": "Newark Primary Hub", "total_capacity_units": 10000},
    ).json()
    wh2 = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-NE2", "name": "Boston Last-Mile Depot", "total_capacity_units": 5000},
    ).json()

    dc1 = client.post(
        "/api/v1/network/centers",
        headers=headers,
        json={
            "warehouse_id": wh1["id"],
            "zone_id": zone_id,
            "dc_tier": "primary_hub",
            "daily_throughput_capacity": 4000,
            "operating_cost_per_unit": "1.50",
        },
    )
    assert dc1.status_code == 201, dc1.text
    dc2 = client.post(
        "/api/v1/network/centers",
        headers=headers,
        json={
            "warehouse_id": wh2["id"],
            "zone_id": zone_id,
            "dc_tier": "last_mile_depot",
            "daily_throughput_capacity": 1200,
            "operating_cost_per_unit": "2.00",
        },
    )
    assert dc2.status_code == 201

    plan = client.post(
        "/api/v1/network/transfers",
        headers=headers,
        json={
            "source_dc_id": dc1.json()["id"],
            "destination_dc_id": dc2.json()["id"],
            "quantity": 200,
            "notes": "Q4 regional safety stock rebalance",
        },
    )
    assert plan.status_code == 201
    assert plan.json()["estimated_cost"] == "300.00"
    assert plan.json()["status"] == "planned"

    disp = client.post(
        f"/api/v1/network/transfers/{plan.json()['id']}/dispatch", headers=headers
    )
    assert disp.status_code == 200
    assert disp.json()["status"] == "dispatched"
    assert disp.json()["shipment_id"] is not None

    analytics = client.get("/api/v1/network/analytics", headers=headers).json()
    assert analytics["total_zones"] == 1
    assert analytics["total_centers"] == 2
    assert analytics["dispatched_transfers"] == 1
    assert analytics["total_estimated_transfer_cost"] == "300.00"
