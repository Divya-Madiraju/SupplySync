"""Tests for Enterprise BI Overview, Filtering, Snapshots, and CSV Export (PR #61)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "BI Analytics Org",
            "organization_slug": "bi-analytics-org",
            "admin_full_name": "BI Architect",
            "admin_email": "bi@analytics.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_executive_bi_overview_snapshots_and_csv_export(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers", headers=headers, json={"code": "SUP-BI1", "name": "Nordic Steel"}
    ).json()
    prod = client.post(
        "/api/v1/products", headers=headers, json={"sku": "SKU-BI-1", "name": "Rotor Housing"}
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-BI1", "name": "Central DC", "total_capacity_units": 1000},
    ).json()

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-BI-001",
            "supplier_id": sup["id"],
            "order_date": "2026-12-01",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-BI-1",
                    "description": "Rotor Housing",
                    "quantity_ordered": 10,
                    "unit_price": "200.00",
                }
            ],
        },
    ).json()
    assert po["total_amount"] == "2000.00"

    client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "origin_name": "Supplier Gate",
            "destination_name": "Central DC",
            "source_warehouse_id": wh["id"],
            "priority": "high",
        },
    )

    ov = client.get("/api/v1/analytics/overview", headers=headers)
    assert ov.status_code == 200, ov.text
    data = ov.json()
    assert data["total_suppliers"] == 1
    assert data["total_purchase_orders"] == 1
    assert data["procurement_expenditure"] == "2000.00"
    assert data["total_shipments"] == 1

    # Capture KPI snapshot & verify custom dashboard persistence
    snap = client.post(
        "/api/v1/analytics/snapshots",
        headers=headers,
        json={"snapshot_name": "Q4 Baseline"},
    )
    assert snap.status_code == 201
    assert snap.json()["metrics"]["total_suppliers"] == 1

    dash = client.post(
        "/api/v1/analytics/dashboards",
        headers=headers,
        json={
            "name": "COO Daily Pulse",
            "layout": {"widgets": ["otd", "spend", "risk"]},
            "filters": {"warehouse_id": wh["id"]},
            "is_default": True,
        },
    )
    assert dash.status_code == 201

    csv_res = client.get("/api/v1/analytics/export", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "procurement_expenditure,2000.00" in csv_res.text
