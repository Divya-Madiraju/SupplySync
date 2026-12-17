"""Tests for Reverse Logistics Foundation & RMA Registration (PR #43)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Returns Org",
            "organization_slug": "returns-org",
            "admin_full_name": "Returns Ops",
            "admin_email": "ops@returns.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_rma_registration_and_reason_filtering(client: TestClient) -> None:
    headers = _auth_headers(client)

    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-RET", "name": "Returns Consolidation Hub"},
    ).json()
    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"origin_name": "Customer Site", "destination_name": "WH-RET"},
    ).json()

    rma = client.post(
        "/api/v1/returns/rmas",
        headers=headers,
        json={
            "shipment_id": shp["id"],
            "warehouse_id": wh["id"],
            "return_type": "customer_return",
            "reason_code": "damaged_in_transit",
            "estimated_cost": "185.00",
            "items": [
                {
                    "sku_snapshot": "SKU-SENSOR-9",
                    "lot_number": "LOT-S9",
                    "quantity_returned": 4,
                    "condition_reported": "damaged",
                }
            ],
        },
    )
    assert rma.status_code == 201, rma.text
    body = rma.json()
    assert body["status"] == "requested"
    assert len(body["items"]) == 1

    filtered = client.get("/api/v1/returns/rmas?reason_code=damaged_in_transit", headers=headers)
    assert filtered.status_code == 200
    assert len(filtered.json()["items"]) == 1
