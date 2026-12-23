"""Tests for Inventory Optimization Intelligence: EOQ, Dynamic ROP, Safety Stock & Rebalance (PR #69)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Opt ML Org",
            "organization_slug": "opt-ml-org",
            "admin_full_name": "Planner",
            "admin_email": "opt@ml.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_inventory_optimization_eoq_rop_and_warehouse_rebalance(client: TestClient) -> None:
    headers = _auth_headers(client)

    wh_surplus = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-OPT-A", "name": "Surplus Hub", "region": "East"},
    ).json()
    wh_deficit = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-OPT-B", "name": "Deficit Hub", "region": "West"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-OPT-1", "name": "Bearing Assembly", "lead_time_days": 5, "unit_cost": "40.00"},
    ).json()

    # Overstocked in WH-OPT-A
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh_surplus["id"],
            "product_id": prod["id"],
            "quantity_delta": 1200,
            "movement_type": "receipt",
            "reorder_point": 50,
            "max_stock_level": 400,
            "unit_cost": "40.00",
        },
    )

    # Low stock in WH-OPT-B (125 received, 120 dispatched -> 5 left on hand with 4/day velocity)
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh_deficit["id"],
            "product_id": prod["id"],
            "quantity_delta": 125,
            "movement_type": "receipt",
            "reorder_point": 60,
            "max_stock_level": 300,
            "unit_cost": "40.00",
        },
    )
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh_deficit["id"],
            "product_id": prod["id"],
            "quantity_delta": -120,
            "movement_type": "dispatch",
        },
    )

    res = client.get("/api/v1/intelligence/inventory-optimization", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total_items_analyzed"] == 2
    assert body["reorder_now_count"] >= 1
    assert body["overstock_items_count"] >= 1
    assert body["total_annual_carrying_cost"] > 0.0
    assert body["estimated_holding_savings"] > 0.0
    assert len(body["rebalance_suggestions"]) == 1
    assert body["rebalance_suggestions"][0]["from_warehouse_id"] == wh_surplus["id"]
    assert body["rebalance_suggestions"][0]["to_warehouse_id"] == wh_deficit["id"]
