"""Tests for Permission-Aware, Tenant-Isolated Global Search (PR #97)."""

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


def test_global_search_cross_domain_rbac_and_tenant_isolation(client: TestClient) -> None:
    h1 = _register(client, "search-alpha", "srch1@example.com")
    h2 = _register(client, "search-beta", "srch2@example.com")

    # Seed matching token "APEX99" across Product, Supplier, PO, Customer Order, Contract & Shipment
    prod = client.post(
        "/api/v1/products",
        headers=h1,
        json={"sku": "APEX99-SKU", "name": "Apex Bearing", "unit_cost": "45.00"},
    ).json()
    sup = client.post(
        "/api/v1/suppliers",
        headers=h1,
        json={"code": "APEX99-SUP", "name": "Apex Industrial Supply"},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=h1,
        json={"code": "WH-SRCH", "name": "Hub 1"},
    ).json()
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=h1,
        json={
            "po_number": "PO-APEX99",
            "supplier_id": sup["id"],
            "order_date": "2026-12-23",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "APEX99-SKU",
                    "description": "Bearings",
                    "quantity_ordered": 10,
                    "unit_price": "45.00",
                }
            ],
        },
    )
    client.post(
        "/api/v1/orders",
        headers=h1,
        json={
            "order_number": "SO-APEX99",
            "customer_name": "Apex Builders",
            "warehouse_id": wh["id"],
            "order_date": "2026-12-23",
            "items": [{"product_id": prod["id"], "quantity_ordered": 2}],
        },
    )
    client.post(
        "/api/v1/contracts",
        headers=h1,
        json={
            "supplier_id": sup["id"],
            "contract_number": "MSA-APEX99",
            "title": "Apex Annual Supply",
            "start_date": "2026-01-01",
            "end_date": "2027-01-01",
            "contract_value": "50000.00",
        },
    )

    # Admin sees all seeded entities matching APEX99
    res_all = client.get("/api/v1/search?q=APEX99", headers=h1)
    assert res_all.status_code == 200
    body = res_all.json()
    assert body["total_results"] == 5
    assert body["category_counts"]["products"] == 1
    assert body["category_counts"]["suppliers"] == 1
    assert body["category_counts"]["purchase_orders"] == 1
    assert body["category_counts"]["customer_orders"] == 1
    assert body["category_counts"]["contracts"] == 1

    # Category filter + pagination
    res_cat = client.get("/api/v1/search?q=APEX99&category=customer_orders", headers=h1).json()
    assert res_cat["total_results"] == 1
    assert res_cat["items"][0]["route"] == "/orders"

    # Tenant isolation: Org Beta gets 0 hits
    assert client.get("/api/v1/search?q=APEX99", headers=h2).json()["total_results"] == 0

    # RBAC check: Warehouse Operator can search products/orders/shipments/returns, NOT suppliers/contracts/POs
    roles = {r["name"]: r["id"] for r in client.get("/api/v1/organizations/roles", headers=h1).json()}
    client.post(
        "/api/v1/organizations/users",
        headers=h1,
        json={
            "email": "whop-srch@example.com",
            "full_name": "Warehouse Op",
            "password": "Password123!",
            "is_org_admin": False,
            "role_ids": [roles["Warehouse Operator"]],
        },
    )
    wh_headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'whop-srch@example.com', 'password': 'Password123!'}).json()['access_token']}"
    }
    wh_search = client.get("/api/v1/search?q=APEX99", headers=wh_headers).json()
    assert "suppliers" not in wh_search["category_counts"]
    assert "purchase_orders" not in wh_search["category_counts"]
    assert "contracts" not in wh_search["category_counts"]
    assert wh_search["category_counts"]["products"] == 1
    assert wh_search["category_counts"]["customer_orders"] == 1
