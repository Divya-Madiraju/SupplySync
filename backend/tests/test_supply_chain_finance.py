"""Tests for Supply Chain Finance Foundation (Payables, Payments, Schedules - PR #52)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Finance Org",
            "organization_slug": "finance-org",
            "admin_full_name": "Controller",
            "admin_email": "controller@finance.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_payables_summary_and_vendor_payment_schedules(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "Apex Packaging Co", "code": "SUP-FIN1"},
    )
    assert sup.status_code == 201
    sup_id = sup.json()["id"]

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-FIN-1", "name": "Corrugated Pallet"},
    )
    assert prod.status_code == 201
    prod_id = prod.json()["id"]

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-FIN-001",
            "supplier_id": sup_id,
            "order_date": "2026-12-01",
            "items": [
                {
                    "product_id": prod_id,
                    "sku_snapshot": "SKU-FIN-1",
                    "description": "Corrugated Pallet",
                    "quantity_ordered": 100,
                    "unit_price": "25.00",
                }
            ],
        },
    )
    assert po.status_code == 201, po.text
    po_id = po.json()["id"]

    inv = client.post(
        "/api/v1/procurement/invoices",
        headers=headers,
        json={
            "invoice_number": "PINV-9001",
            "purchase_order_id": po_id,
            "supplier_id": sup_id,
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "amount": "2500.00",
        },
    )
    assert inv.status_code == 201, inv.text
    pinv_id = inv.json()["id"]

    pay = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "supplier_id": sup_id,
            "purchase_invoice_id": pinv_id,
            "amount": "2500.00",
            "payment_method": "ach",
            "scheduled_date": "2026-12-28",
            "notes": "Net-30 batch run",
        },
    )
    assert pay.status_code == 201, pay.text
    assert pay.json()["payment_number"].startswith("PAY-")
    assert pay.json()["status"] == "pending_approval"

    sched = client.post(
        "/api/v1/finance/schedules",
        headers=headers,
        json={
            "schedule_name": "Q1 Supplier Installment",
            "supplier_id": sup_id,
            "purchase_invoice_id": pinv_id,
            "total_amount": "2500.00",
            "installment_count": 2,
            "frequency": "biweekly",
            "next_due_date": "2026-12-15",
        },
    )
    assert sched.status_code == 201

    payables = client.get("/api/v1/finance/payables", headers=headers)
    assert payables.status_code == 200
    body = payables.json()
    assert body["outstanding_purchase_invoices"] == 1
    assert body["outstanding_purchase_amount"] == "2500.00"
    assert body["pending_payments_count"] == 1
