"""Tests for 3-way PO/GRN/Invoice Matching and Freight Invoice Reconciliation (PR #54)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Recon Org",
            "organization_slug": "recon-org",
            "admin_full_name": "Auditor",
            "admin_email": "auditor@recon.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_three_way_po_grn_invoice_reconciliation_detects_short_ship_variance(
    client: TestClient,
) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "Recon Supplier", "code": "SUP-RCN1"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-RCN-1", "name": "Control Board"},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-RCN", "name": "Recon Warehouse"},
    ).json()

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-RCN-001",
            "supplier_id": sup["id"],
            "order_date": "2026-12-01",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-RCN-1",
                    "description": "Control Board",
                    "quantity_ordered": 10,
                    "unit_price": "100.00",
                }
            ],
        },
    ).json()
    client.post(f"/api/v1/procurement/purchase-orders/{po['id']}/approve", headers=headers)
    po_item_id = po["items"][0]["id"]

    # Partial receipt of only 8 units -> expected invoice amount is 800.00
    grn = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/receive",
        headers=headers,
        json={
            "grn_number": "GRN-RCN-001",
            "warehouse_id": wh["id"],
            "items": [{"po_item_id": po_item_id, "quantity_received": 8, "quantity_rejected": 2}],
        },
    )
    assert grn.status_code == 201, grn.text

    # Supplier bills for all 10 units ($1000.00) -> $200.00 overcharge variance!
    pinv = client.post(
        "/api/v1/procurement/invoices",
        headers=headers,
        json={
            "invoice_number": "PINV-RCN-001",
            "purchase_order_id": po["id"],
            "supplier_id": sup["id"],
            "invoice_date": "2026-12-03",
            "due_date": "2027-01-02",
            "amount": "1000.00",
        },
    ).json()

    recon = client.post(
        f"/api/v1/finance/reconciliations/purchase-invoice/{pinv['id']}",
        headers=headers,
        json={"notes": "Short-shipped 2 units on GRN"},
    )
    assert recon.status_code == 201, recon.text
    r_data = recon.json()
    assert r_data["expected_amount"] == "800.00"
    assert r_data["invoiced_amount"] == "1000.00"
    assert r_data["variance_amount"] == "200.00"
    assert r_data["match_status"] == "variance_detected"

    summary = client.get("/api/v1/finance/variance-summary", headers=headers).json()
    assert summary["total_reconciliations"] == 1
    assert summary["variance_count"] == 1
    assert summary["net_variance_amount"] == "200.00"
