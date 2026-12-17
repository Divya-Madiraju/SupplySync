"""Integration tests for product categories and SKU master catalog."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, slug: str, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Org {slug}",
            "organization_slug": slug,
            "admin_full_name": "Admin",
            "admin_email": email,
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_product_category_and_sku_lifecycle(client: TestClient) -> None:
    headers_a = _auth_headers(client, "prod-a", "a@prod.com")
    headers_b = _auth_headers(client, "prod-b", "b@prod.com")

    cat_res = client.post(
        "/api/v1/products/categories",
        headers=headers_a,
        json={"code": "pharma-cold", "name": "Cold-Chain Pharmaceuticals"},
    )
    assert cat_res.status_code == 201
    cat_id = cat_res.json()["id"]
    assert cat_res.json()["code"] == "PHARMA-COLD"

    prod_res = client.post(
        "/api/v1/products",
        headers=headers_a,
        json={
            "sku": "vac-100",
            "name": "Biologics Storage Vial Pack",
            "category_id": cat_id,
            "unit_of_measure": "CASE",
            "unit_cost": "142.50",
            "unit_price": "215.00",
            "lead_time_days": 14,
            "reorder_point": 50,
            "safety_stock": 25,
            "is_cold_chain": True,
            "requires_batch_tracking": True,
        },
    )
    assert prod_res.status_code == 201
    prod = prod_res.json()
    assert prod["sku"] == "VAC-100"
    assert prod["is_cold_chain"] is True

    # Duplicate SKU rejected
    dup = client.post(
        "/api/v1/products",
        headers=headers_a,
        json={"sku": "VAC-100", "name": "Duplicate SKU"},
    )
    assert dup.status_code == 409

    # Search & filter
    list_res = client.get("/api/v1/products?search=Biologics&cold_chain_only=true", headers=headers_a)
    assert list_res.status_code == 200
    assert list_res.json()["meta"]["total_items"] == 1

    # Update SKU
    patch_res = client.patch(
        f"/api/v1/products/{prod['id']}",
        headers=headers_a,
        json={"lead_time_days": 10, "safety_stock": 30},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["lead_time_days"] == 10

    # Tenant B cannot read Org A's product
    cross = client.get(f"/api/v1/products/{prod['id']}", headers=headers_b)
    assert cross.status_code == 404
