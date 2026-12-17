"""Tests for Return Inspection & Warehouse Inventory Restocking (PR #45)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "RMA Insp Org",
            "organization_slug": "rma-insp-org",
            "admin_full_name": "Returns Inspector",
            "admin_email": "insp@rmainsp.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_return_inspection_restocks_warehouse_inventory(client: TestClient) -> None:
    headers = _auth_headers(client)

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-RST-1", "name": "Industrial Router"},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-RST", "name": "Central Restock Hub"},
    ).json()

    rma = client.post(
        "/api/v1/returns/rmas",
        headers=headers,
        json={
            "warehouse_id": wh["id"],
            "reason_code": "excess_stock",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-RST-1",
                    "quantity_returned": 6,
                    "condition_reported": "intact",
                }
            ],
        },
    ).json()
    rid = rma["id"]

    client.post(f"/api/v1/returns/rmas/{rid}/approve", headers=headers)
    client.post(f"/api/v1/returns/rmas/{rid}/receive", headers=headers)

    insp = client.post(
        f"/api/v1/returns/rmas/{rid}/inspect",
        headers=headers,
        json={
            "inspected_condition": "resalable",
            "recommended_disposition": "restock",
            "restock_quantity": 6,
            "notes": "Factory sealed, verified intact",
        },
    )
    assert insp.status_code == 201, insp.text

    inv = client.get(f"/api/v1/inventory?warehouse_id={wh['id']}", headers=headers).json()["items"]
    assert len(inv) == 1
    assert inv[0]["quantity_on_hand"] == 6
