"""Tests for Procurement Intelligence: Reorder Timing, Supplier Ranking & PO Cost Anomalies (PR #70)."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Proc Intel Org",
            "organization_slug": "proc-intel-org",
            "admin_full_name": "Buyer Lead",
            "admin_email": "buyer@procintel.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_procurement_intelligence_recommendations_rankings_and_cost_anomalies(client: TestClient) -> None:
    headers = _auth_headers(client)

    s_best = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-BEST", "name": "Prime Components"},
    ).json()
    s_high = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-HIGH", "name": "Overpriced Imports"},
    ).json()

    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-PI-1", "name": "Main Plant", "region": "Midwest"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-PI-1", "name": "Stepper Motor", "lead_time_days": 7, "unit_cost": "50.00"},
    ).json()

    # Low stock position + outbound demand to trigger critical purchase recommendation
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh["id"],
            "product_id": prod["id"],
            "quantity_delta": 80,
            "movement_type": "receipt",
            "reorder_point": 50,
            "unit_cost": "50.00",
        },
    )
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh["id"],
            "product_id": prod["id"],
            "quantity_delta": -75,
            "movement_type": "dispatch",
        },
    )

    # Best supplier normal pricing PO
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-PI-NORM",
            "supplier_id": s_best["id"],
            "order_date": date.today().isoformat(),
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-PI-1",
                    "description": "Stepper Motor",
                    "quantity_ordered": 50,
                    "unit_price": "48.00",
                }
            ],
        },
    )

    # Cost-anomalous PO (+80% over catalog $50 benchmark)
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-PI-SPIKE",
            "supplier_id": s_high["id"],
            "order_date": date.today().isoformat(),
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-PI-1",
                    "description": "Stepper Motor",
                    "quantity_ordered": 20,
                    "unit_price": "90.00",
                }
            ],
        },
    )

    res = client.get("/api/v1/intelligence/procurement", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total_reorder_recommendations"] == 1
    assert body["purchase_recommendations"][0]["recommended_supplier_id"] == s_best["id"]
    assert body["supplier_rankings"][0]["supplier_id"] == s_best["id"]
    assert len(body["cost_anomalies"]) == 1
    assert body["cost_anomalies"][0]["po_number"] == "PO-PI-SPIKE"
    assert body["cost_anomalies"][0]["variance_pct"] == 80.0
