"""Integration tests for end-to-end procurement lifecycle (Requisition -> RFQ -> PO -> GRN -> Invoice)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _setup_org(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Procurement Org",
            "organization_slug": "proc-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@proc.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_full_procurement_workflow(client: TestClient) -> None:
    headers = _setup_org(client)

    # Create supplier and product
    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-P1", "name": "Global Steel Ltd"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "STL-500", "name": "Stainless Coil", "unit_cost": "100.00"},
    ).json()

    # Budget
    budget = client.post(
        "/api/v1/procurement/budgets",
        headers=headers,
        json={"fiscal_year": 2026, "department": "Operations", "allocated_amount": "50000.00"},
    )
    assert budget.status_code == 201

    # Requisition + Approval
    req = client.post(
        "/api/v1/procurement/requisitions",
        headers=headers,
        json={
            "requisition_number": "PR-2026-001",
            "department": "Operations",
            "priority": "high",
            "estimated_total": "2500.00",
        },
    )
    assert req.status_code == 201
    req_id = req.json()["id"]
    assert client.post(f"/api/v1/procurement/requisitions/{req_id}/approve", headers=headers).status_code == 200

    # RFQ + Supplier Quotation
    rfq = client.post(
        "/api/v1/procurement/rfqs",
        headers=headers,
        json={"rfq_number": "RFQ-001", "title": "Q4 Steel Coils", "requisition_id": req_id},
    ).json()
    quote = client.post(
        f"/api/v1/procurement/rfqs/{rfq['id']}/quotations",
        headers=headers,
        json={"supplier_id": sup["id"], "quoted_total": "2400.00", "lead_time_days": 5},
    )
    assert quote.status_code == 201

    # Create Purchase Order -> Pending Approval -> Approve
    po_res = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-2026-001",
            "supplier_id": sup["id"],
            "requisition_id": req_id,
            "quotation_id": quote.json()["id"],
            "order_date": "2026-12-17",
            "expected_delivery_date": "2026-12-24",
            "tax_amount": "120.00",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "STL-500",
                    "description": "Stainless Coil",
                    "quantity_ordered": 24,
                    "unit_price": "100.00",
                }
            ],
        },
    )
    assert po_res.status_code == 201
    po = po_res.json()
    assert po["subtotal"] == "2400.00"
    assert po["total_amount"] == "2520.00"
    po_item_id = po["items"][0]["id"]

    # Goods receipt before approval fails
    assert (
        client.post(
            f"/api/v1/procurement/purchase-orders/{po['id']}/receive",
            headers=headers,
            json={"grn_number": "GRN-1", "items": [{"po_item_id": po_item_id, "quantity_received": 10}]},
        ).status_code
        == 422
    )

    # Approve PO
    assert client.post(f"/api/v1/procurement/purchase-orders/{po['id']}/approve", headers=headers).status_code == 200

    # Partial receipt (10 of 24)
    grn1 = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/receive",
        headers=headers,
        json={"grn_number": "GRN-2026-01", "items": [{"po_item_id": po_item_id, "quantity_received": 10}]},
    )
    assert grn1.status_code == 201
    assert client.get(f"/api/v1/procurement/purchase-orders/{po['id']}", headers=headers).json()["status"] == "partially_received"

    # Final receipt (14 of 24)
    grn2 = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/receive",
        headers=headers,
        json={"grn_number": "GRN-2026-02", "items": [{"po_item_id": po_item_id, "quantity_received": 14}]},
    )
    assert grn2.status_code == 201
    assert client.get(f"/api/v1/procurement/purchase-orders/{po['id']}", headers=headers).json()["status"] == "received"

    # Invoice matching
    inv = client.post(
        "/api/v1/procurement/invoices",
        headers=headers,
        json={
            "invoice_number": "INV-8801",
            "purchase_order_id": po["id"],
            "invoice_date": "2026-12-17",
            "due_date": "2027-01-16",
            "amount": "2520.00",
        },
    )
    assert inv.status_code == 201
    assert inv.json()["status"] == "matched"

    summary = client.get("/api/v1/procurement/summary", headers=headers).json()
    assert summary["total_purchase_orders"] == 1
    assert summary["received_orders"] == 1
    assert summary["total_committed_spend"] == "2520.00"
