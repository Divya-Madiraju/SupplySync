"""Tests for Comparative Supplier BI Analytics (PR #62)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Supplier BI Org",
            "organization_slug": "supplier-bi-org",
            "admin_full_name": "Sourcing Lead",
            "admin_email": "sourcing@bi.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_supplier_comparative_analytics_ranking_and_delay_detection(client: TestClient) -> None:
    headers = _auth_headers(client)

    s_good = client.post(
        "/api/v1/suppliers", headers=headers, json={"code": "SUP-GOOD", "name": "Precision Alpha"}
    ).json()
    s_late = client.post(
        "/api/v1/suppliers", headers=headers, json={"code": "SUP-LATE", "name": "Lagging Beta"}
    ).json()
    prod = client.post(
        "/api/v1/products", headers=headers, json={"sku": "SKU-SBI-1", "name": "Valve Kit"}
    ).json()

    po_good = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-GOOD-1",
            "supplier_id": s_good["id"],
            "order_date": "2026-12-01",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-SBI-1",
                    "description": "Valve Kit",
                    "quantity_ordered": 10,
                    "unit_price": "50.00",
                }
            ],
        },
    ).json()
    po_late = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-LATE-1",
            "supplier_id": s_late["id"],
            "order_date": "2026-12-01",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-SBI-1",
                    "description": "Valve Kit",
                    "quantity_ordered": 10,
                    "unit_price": "50.00",
                }
            ],
        },
    ).json()

    # Delayed shipment + 10% defect rate on Lagging Beta
    shp_late = client.post(
        f"/api/v1/shipments/from-purchase-order/{po_late['id']}",
        headers=headers,
        json={"origin_name": "Port A", "destination_name": "DC 1"},
    )
    assert shp_late.status_code == 201, shp_late.text
    ev_late = client.post(
        f"/api/v1/shipments/{shp_late.json()['id']}/tracking-events",
        headers=headers,
        json={"event_type": "delay_reported", "location_name": "Customs Hold", "source": "manual"},
    )
    assert ev_late.status_code == 201, ev_late.text
    client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={
            "supplier_id": s_late["id"],
            "product_id": prod["id"],
            "inspected_quantity": 100,
            "accepted_quantity": 90,
            "rejected_quantity": 10,
        },
    )

    # Clean delivered shipment on Precision Alpha
    shp_good = client.post(
        f"/api/v1/shipments/from-purchase-order/{po_good['id']}",
        headers=headers,
        json={"origin_name": "Port B", "destination_name": "DC 1"},
    )
    assert shp_good.status_code == 201, shp_good.text
    ev_good = client.post(
        f"/api/v1/shipments/{shp_good.json()['id']}/tracking-events",
        headers=headers,
        json={"event_type": "delivered", "location_name": "DC 1 Dock", "source": "manual"},
    )
    assert ev_good.status_code == 201, ev_good.text

    res = client.get("/api/v1/analytics/suppliers", headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total_suppliers"] == 2
    assert body["suppliers"][0]["name"] == "Precision Alpha"
    assert body["suppliers"][0]["composite_reliability_score"] == 100.0
    assert "Lagging Beta" in body["delay_risk_suppliers"]
    assert body["suppliers"][1]["defect_rate_pct"] == 10.0
