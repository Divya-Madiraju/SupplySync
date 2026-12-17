"""Tests for Vendor Payment Approvals, Execution, and Invoice Settlement (PR #53)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Pay Settlement Org",
            "organization_slug": "pay-settlement-org",
            "admin_full_name": "Treasurer",
            "admin_email": "treasurer@pay.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_vendor_payment_approve_and_settle_purchase_invoice(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "Nordic Fasteners", "code": "SUP-PAY1"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-PAY-1", "name": "Titanium Bolt Pack"},
    ).json()
    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-PAY-001",
            "supplier_id": sup["id"],
            "order_date": "2026-12-01",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-PAY-1",
                    "description": "Titanium Bolt Pack",
                    "quantity_ordered": 10,
                    "unit_price": "150.00",
                }
            ],
        },
    ).json()
    pinv = client.post(
        "/api/v1/procurement/invoices",
        headers=headers,
        json={
            "invoice_number": "PINV-PAY-1",
            "purchase_order_id": po["id"],
            "supplier_id": sup["id"],
            "invoice_date": "2026-12-02",
            "due_date": "2026-12-30",
            "amount": "1500.00",
        },
    ).json()

    pay = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "purchase_invoice_id": pinv["id"],
            "amount": "1500.00",
            "payment_method": "wire",
            "scheduled_date": "2026-12-20",
        },
    )
    assert pay.status_code == 201
    pay_id = pay.json()["id"]

    # Cannot execute before approval
    early_exec = client.post(f"/api/v1/finance/payments/{pay_id}/execute", headers=headers)
    assert early_exec.status_code == 422

    approved = client.post(f"/api/v1/finance/payments/{pay_id}/approve", headers=headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    executed = client.post(
        f"/api/v1/finance/payments/{pay_id}/execute",
        headers=headers,
        json={"reference_code": "WIRE-2026-8812", "notes": "Settled in full"},
    )
    assert executed.status_code == 200
    assert executed.json()["status"] == "paid"
    assert executed.json()["reference_code"] == "WIRE-2026-8812"

    payables = client.get("/api/v1/finance/payables", headers=headers).json()
    assert payables["outstanding_purchase_invoices"] == 0
    assert payables["paid_payments_total"] == "1500.00"
