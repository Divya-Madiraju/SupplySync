"""Tests for Procurement Spend, HHI Concentration, and Budget Analytics (PR #63)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Proc BI Org",
            "organization_slug": "proc-bi-org",
            "admin_full_name": "Spend Analyst",
            "admin_email": "spend@bi.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_procurement_spend_trend_hhi_and_budget_utilization(client: TestClient) -> None:
    headers = _auth_headers(client)

    s1 = client.post(
        "/api/v1/suppliers", headers=headers, json={"code": "SUP-P1", "name": "Bulk Metals"}
    ).json()
    s2 = client.post(
        "/api/v1/suppliers", headers=headers, json={"code": "SUP-P2", "name": "Fasteners Inc"}
    ).json()
    prod = client.post(
        "/api/v1/products", headers=headers, json={"sku": "SKU-PBI-1", "name": "Sheet Alloy"}
    ).json()

    client.post(
        "/api/v1/finance/budgets",
        headers=headers,
        json={
            "fiscal_year": 2026,
            "department": "Manufacturing",
            "allocated_amount": "20000.00",
            "spent_amount": "10000.00",
        },
    )

    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-PBI-1",
            "supplier_id": s1["id"],
            "order_date": "2026-11-10",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-PBI-1",
                    "description": "Sheet Alloy",
                    "quantity_ordered": 60,
                    "unit_price": "100.00",
                }
            ],
        },
    )
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-PBI-2",
            "supplier_id": s2["id"],
            "order_date": "2026-12-05",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-PBI-1",
                    "description": "Sheet Alloy",
                    "quantity_ordered": 40,
                    "unit_price": "100.00",
                }
            ],
        },
    )

    res = client.get("/api/v1/analytics/procurement", headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total_po_count"] == 2
    assert body["total_spend"] == "10000.00"
    # 60%^2 + 40%^2 = 3600 + 1600 = 5200.0 HHI
    assert body["hhi_concentration_index"] == 5200.0
    assert len(body["monthly_spend_trend"]) == 2
    assert len(body["budget_utilization"]) == 1
