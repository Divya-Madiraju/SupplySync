"""Tests for Transporter and Contract Management (PR #12)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Trans Org",
            "organization_slug": "trans-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@trans.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_transporter_contracts_and_performance_report(client: TestClient) -> None:
    headers = _auth_headers(client)
    t_res = client.post(
        "/api/v1/transportation/transporters",
        headers=headers,
        json={
            "code": "tr-atlas",
            "name": "Atlas Freight Express",
            "service_modes": "road,intermodal",
            "base_rate_per_km": "2.10",
        },
    )
    assert t_res.status_code == 201
    t_id = t_res.json()["id"]

    contract = client.post(
        f"/api/v1/transportation/transporters/{t_id}/contracts",
        headers=headers,
        json={
            "contract_number": "TC-2026-01",
            "title": "Midwest Dedicated Linehaul",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "committed_capacity_shipments": 250,
            "rate_per_km": "1.95",
        },
    )
    assert contract.status_code == 201

    # Link two shipments with carrier_name="Atlas Freight Express"
    s1 = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"origin_name": "Chicago Hub", "destination_name": "Detroit DC", "carrier_name": "Atlas Freight Express"},
    ).json()
    client.patch(f"/api/v1/shipments/{s1['id']}", headers=headers, json={"status": "dispatched"})
    client.patch(f"/api/v1/shipments/{s1['id']}", headers=headers, json={"status": "delivered"})

    s2 = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"origin_name": "Dallas Hub", "destination_name": "Austin DC", "carrier_name": "Atlas Freight Express"},
    ).json()
    client.patch(f"/api/v1/shipments/{s2['id']}", headers=headers, json={"status": "dispatched"})
    client.patch(f"/api/v1/shipments/{s2['id']}", headers=headers, json={"status": "delayed"})

    perf = client.get(f"/api/v1/transportation/transporters/{t_id}/performance", headers=headers)
    assert perf.status_code == 200
    body = perf.json()
    assert body["active_contracts"] == 1
    assert body["matched_shipments"] == 2
    assert body["calculated_on_time_pct"] == "50.00"
