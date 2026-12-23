"""Tests for Customer Orders, Transactional Reservation, Partial Fulfillment, Cancellation & RBAC (PR #96)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register(client: TestClient, slug: str, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Org {slug}",
            "organization_slug": slug,
            "admin_full_name": f"Admin {slug}",
            "admin_email": email,
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_customer_order_lifecycle_inventory_reservation_and_rollback(client: TestClient) -> None:
    h1 = _register(client, "orders-alpha", "ordersa@example.com")
    h2 = _register(client, "orders-beta", "ordersb@example.com")

    # Seed Warehouse + Product + Inventory (10 units on hand)
    wh = client.post("/api/v1/warehouses", headers=h1, json={"code": "WH-ORD-1", "name": "East DC"}).json()
    prod = client.post(
        "/api/v1/products",
        headers=h1,
        json={"sku": "ORD-SKU-10", "name": "Control Module", "unit_cost": "75.00"},
    ).json()
    adj = client.post(
        "/api/v1/inventory/adjustments",
        headers=h1,
        json={
            "warehouse_id": wh["id"],
            "product_id": prod["id"],
            "quantity_delta": 10,
            "movement_type": "receipt",
        },
    )
    assert adj.status_code == 200

    # 1. Oversell check: order for 15 units fails allocation atomically (0 reserved)
    big_ord = client.post(
        "/api/v1/orders",
        headers=h1,
        json={
            "order_number": "SO-1001",
            "customer_name": "Global Motors",
            "warehouse_id": wh["id"],
            "order_date": "2026-12-23",
            "items": [{"product_id": prod["id"], "quantity_ordered": 15, "unit_price": "90.00"}],
        },
    )
    assert big_ord.status_code == 201
    big_id = big_ord.json()["id"]
    assert client.post(f"/api/v1/orders/{big_id}/allocate", headers=h1).status_code == 422

    inv_after_fail = client.get(f"/api/v1/inventory?warehouse_id={wh['id']}", headers=h1).json()["items"][0]
    assert inv_after_fail["quantity_reserved"] == 0
    assert client.post(f"/api/v1/orders/{big_id}/cancel", headers=h1).json()["status"] == "cancelled"

    # 2. Valid order for 6 units: draft -> confirmed -> allocated -> partially_fulfilled -> fulfilled
    ord1 = client.post(
        "/api/v1/orders",
        headers=h1,
        json={
            "order_number": "SO-1002",
            "customer_name": "Pacific Manufacturing",
            "destination_city": "Seattle",
            "warehouse_id": wh["id"],
            "order_date": "2026-12-23",
            "items": [{"product_id": prod["id"], "quantity_ordered": 6, "unit_price": "100.00"}],
        },
    )
    assert ord1.status_code == 201
    o1_id = ord1.json()["id"]
    item_id = ord1.json()["items"][0]["id"]

    assert client.post(f"/api/v1/orders/{o1_id}/confirm", headers=h1).json()["status"] == "confirmed"
    alloc = client.post(f"/api/v1/orders/{o1_id}/allocate", headers=h1)
    assert alloc.status_code == 200
    assert alloc.json()["status"] == "allocated"
    assert alloc.json()["items"][0]["quantity_allocated"] == 6

    # Duplicate allocation blocked
    assert client.post(f"/api/v1/orders/{o1_id}/allocate", headers=h1).status_code == 422

    inv_mid = client.get(f"/api/v1/inventory?warehouse_id={wh['id']}", headers=h1).json()["items"][0]
    assert inv_mid["quantity_on_hand"] == 10
    assert inv_mid["quantity_reserved"] == 6

    # Partial fulfillment of 2 units
    part = client.post(
        f"/api/v1/orders/{o1_id}/fulfill",
        headers=h1,
        json={"items": [{"order_item_id": item_id, "quantity": 2}], "notes": "Batch 1"},
    )
    assert part.status_code == 200
    assert part.json()["status"] == "partially_fulfilled"
    assert part.json()["items"][0]["quantity_fulfilled"] == 2

    # Attempt over-fulfillment (> 4 remaining) fails
    assert (
        client.post(
            f"/api/v1/orders/{o1_id}/fulfill",
            headers=h1,
            json={"items": [{"order_item_id": item_id, "quantity": 5}]},
        ).status_code
        == 422
    )

    # Fulfill remaining 4 units -> fulfilled + StockMovement recorded
    full = client.post(f"/api/v1/orders/{o1_id}/fulfill", headers=h1, json={})
    assert full.status_code == 200
    assert full.json()["status"] == "fulfilled"

    inv_end = client.get(f"/api/v1/inventory?warehouse_id={wh['id']}", headers=h1).json()["items"][0]
    assert inv_end["quantity_on_hand"] == 4
    assert inv_end["quantity_reserved"] == 0

    # Create outbound shipment & verify duplicate prevention
    shp = client.post(f"/api/v1/orders/{o1_id}/create-shipment", headers=h1)
    assert shp.status_code == 201
    assert shp.json()["shipment_number"] == "SHP-SO-1002"
    assert client.post(f"/api/v1/orders/{o1_id}/create-shipment", headers=h1).status_code == 409

    # 3. Order 3: allocate 4 -> cancel -> verify reservation released back to 0
    ord3 = client.post(
        "/api/v1/orders",
        headers=h1,
        json={
            "order_number": "SO-1003",
            "customer_name": "Cancel Test Co",
            "warehouse_id": wh["id"],
            "order_date": "2026-12-23",
            "auto_confirm": True,
            "items": [{"product_id": prod["id"], "quantity_ordered": 4, "unit_price": "50.00"}],
        },
    ).json()
    assert client.post(f"/api/v1/orders/{ord3['id']}/allocate", headers=h1).status_code == 200
    assert client.get(f"/api/v1/inventory?warehouse_id={wh['id']}", headers=h1).json()["items"][0]["quantity_reserved"] == 4
    assert client.post(f"/api/v1/orders/{ord3['id']}/cancel", headers=h1, json={"reason": "Customer withdrew"}).json()["status"] == "cancelled"
    assert client.get(f"/api/v1/inventory?warehouse_id={wh['id']}", headers=h1).json()["items"][0]["quantity_reserved"] == 0

    # Analytics & cross-tenant isolation + RBAC check
    analytics = client.get("/api/v1/orders/analytics", headers=h1).json()
    assert analytics["fulfilled_orders"] == 1
    assert analytics["cancelled_orders"] == 2
    assert client.get(f"/api/v1/orders/{o1_id}", headers=h2).status_code == 404

    roles = {r["name"]: r["id"] for r in client.get("/api/v1/organizations/roles", headers=h1).json()}
    client.post(
        "/api/v1/organizations/users",
        headers=h1,
        json={
            "email": "analyst-ord@example.com",
            "full_name": "Analyst",
            "password": "Password123!",
            "is_org_admin": False,
            "role_ids": [roles["Read-Only Analyst"]],
        },
    )
    analyst_h = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'analyst-ord@example.com', 'password': 'Password123!'}).json()['access_token']}"
    }
    assert client.get("/api/v1/orders", headers=analyst_h).status_code == 200
    assert (
        client.post(
            "/api/v1/orders",
            headers=analyst_h,
            json={
                "order_number": "SO-FORBID",
                "customer_name": "Blocked",
                "warehouse_id": wh["id"],
                "order_date": "2026-12-23",
                "items": [{"product_id": prod["id"], "quantity_ordered": 1}],
            },
        ).status_code
        == 403
    )
