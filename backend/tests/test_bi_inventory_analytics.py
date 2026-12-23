"""Tests for Inventory Valuation, Turnover, and Expiring Lot BI Analytics (PR #64)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Inv BI Org",
            "organization_slug": "inv-bi-org",
            "admin_full_name": "Inventory Analyst",
            "admin_email": "invbi@example.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_inventory_bi_valuation_turnover_and_expiring_lots(client: TestClient) -> None:
    headers = _auth_headers(client)

    wh1 = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-INV-1", "name": "East Hub", "region": "East", "total_capacity_units": 1000},
    ).json()
    wh2 = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-INV-2", "name": "West Hub", "region": "West", "total_capacity_units": 2000},
    ).json()

    p1 = client.post("/api/v1/products", headers=headers, json={"sku": "SKU-INV-A", "name": "Sensor A"}).json()
    p2 = client.post("/api/v1/products", headers=headers, json={"sku": "SKU-INV-B", "name": "Valve B"}).json()

    soon = (date.today() + timedelta(days=12)).isoformat()

    # Warehouse 1: 120 units received -> 20 dispatched = 100 remaining @ $25 = $2,500 (low stock rop=110, expiring soon)
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh1["id"],
            "product_id": p1["id"],
            "lot_number": "LOT-EXP-12",
            "expiry_date": soon,
            "quantity_delta": 120,
            "movement_type": "receipt",
            "reorder_point": 110,
            "max_stock_level": 500,
            "unit_cost": "25.00",
        },
    )
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh1["id"],
            "product_id": p1["id"],
            "lot_number": "LOT-EXP-12",
            "quantity_delta": -20,
            "movement_type": "dispatch",
        },
    )

    # Warehouse 2: 300 units @ $10 = $3,000 (overstock max_stock_level=250)
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh2["id"],
            "product_id": p2["id"],
            "lot_number": "LOT-OVER-1",
            "quantity_delta": 300,
            "movement_type": "receipt",
            "reorder_point": 20,
            "max_stock_level": 250,
            "unit_cost": "10.00",
        },
    )

    res = client.get("/api/v1/analytics/inventory", headers=headers)
    assert res.status_code == 200
    body = res.json()

    assert Decimal(body["total_inventory_valuation"]) == Decimal("5500.00")
    assert Decimal(body["total_units_on_hand"]) == Decimal("400")
    assert body["total_sku_positions"] == 2
    assert body["low_stock_count"] == 1
    assert body["overstock_count"] == 1
    assert body["expiring_within_30d_count"] == 1
    assert body["overall_turnover_ratio"] == 0.05  # 20 / 400
    assert len(body["warehouses"]) == 2
    assert body["expiring_lots"][0]["lot_number"] == "LOT-EXP-12"

    # Warehouse filter narrows metrics to East Hub only
    wh_res = client.get(f"/api/v1/analytics/inventory?warehouse_id={wh1['id']}", headers=headers)
    assert wh_res.status_code == 200
    wh_body = wh_res.json()
    assert Decimal(wh_body["total_inventory_valuation"]) == Decimal("2500.00")
    assert wh_body["warehouses"][0]["turnover_ratio"] == 0.2  # 20 / 100
