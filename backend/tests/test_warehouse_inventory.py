"""Integration tests for WMS, stock balances, low-stock alerts, and inter-warehouse transfers."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "WMS Org",
            "organization_slug": "wms-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@wms.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_warehouse_inventory_and_transfer_workflow(client: TestClient) -> None:
    headers = _auth_headers(client)

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": "MED-900",
            "name": "Diagnostic Sensor Kit",
            "unit_cost": "50.00",
            "reorder_point": 30,
            "safety_stock": 15,
        },
    ).json()

    wh1 = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-EAST", "name": "East Coast Hub", "total_capacity_units": 1000},
    ).json()
    wh2 = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-WEST", "name": "West Coast Hub", "total_capacity_units": 1000},
    ).json()

    # Add storage bin & warehouse task
    bin_res = client.post(
        f"/api/v1/warehouses/{wh1['id']}/bins",
        headers=headers,
        json={"bin_code": "A-01-01", "zone": "A", "bin_type": "standard"},
    )
    assert bin_res.status_code == 201

    task = client.post(
        f"/api/v1/warehouses/{wh1['id']}/tasks",
        headers=headers,
        json={"task_type": "putaway", "reference_code": "GRN-001", "priority": "high"},
    )
    assert task.status_code == 201
    assert (
        client.patch(
            f"/api/v1/warehouses/tasks/{task.json()['id']}",
            headers=headers,
            json={"status": "completed"},
        ).json()["status"]
        == "completed"
    )

    # Stock receipt into WH-EAST
    adj = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh1["id"],
            "bin_id": bin_res.json()["id"],
            "product_id": prod["id"],
            "lot_number": "LOT-2026-A",
            "quantity_delta": 100,
            "movement_type": "receipt",
        },
    )
    assert adj.status_code == 200
    assert adj.json()["quantity_on_hand"] == 100
    assert adj.json()["stock_status"] == "healthy"

    # Inter-warehouse transfer of 80 units -> WH-EAST drops to 20 (low_stock <= 30)
    tr = client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={
            "transfer_number": "TRF-001",
            "source_warehouse_id": wh1["id"],
            "destination_warehouse_id": wh2["id"],
            "product_id": prod["id"],
            "quantity": 80,
        },
    )
    assert tr.status_code == 201
    tr_id = tr.json()["id"]

    low_stock = client.get("/api/v1/inventory?low_stock_only=true", headers=headers).json()
    assert low_stock["meta"]["total_items"] == 1
    assert low_stock["items"][0]["stock_status"] == "low_stock"

    # Complete transfer -> WH-WEST receives 80 units
    done = client.post(f"/api/v1/inventory/transfers/{tr_id}/complete", headers=headers)
    assert done.status_code == 200
    assert done.json()["status"] == "completed"

    val = client.get("/api/v1/inventory/valuation", headers=headers).json()
    assert val["total_units_on_hand"] == 100
    assert val["total_inventory_value"] == "5000.00"
    assert val["low_stock_count"] == 1
