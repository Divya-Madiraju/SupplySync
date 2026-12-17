"""Tests for Freight Invoice Variance Auditing, Payment Rules, and Audit Report (PR #22)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "FrInv Org",
            "organization_slug": "frinv-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@frinv.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_freight_invoice_audit_dispute_and_payment(client: TestClient) -> None:
    headers = _auth_headers(client)

    # Matching invoice -> auto-approved -> payable
    ok_inv = client.post(
        "/api/v1/freight/invoices",
        headers=headers,
        json={
            "invoice_number": "FI-1001",
            "invoice_date": "2026-12-17",
            "due_date": "2027-01-16",
            "estimated_amount": "1000.00",
            "billed_amount": "1020.00",
        },
    )
    assert ok_inv.status_code == 201
    assert ok_inv.json()["audit_status"] == "approved"

    paid = client.post(
        f"/api/v1/freight/invoices/{ok_inv.json()['id']}/pay",
        headers=headers,
        json={"payment_reference": "ACH-99102"},
    )
    assert paid.status_code == 200
    assert paid.json()["audit_status"] == "paid"

    # Over-billed invoice (>5% variance) -> disputed -> cannot pay
    bad_inv = client.post(
        "/api/v1/freight/invoices",
        headers=headers,
        json={
            "invoice_number": "FI-1002",
            "invoice_date": "2026-12-17",
            "due_date": "2027-01-16",
            "estimated_amount": "1000.00",
            "billed_amount": "1250.00",
        },
    )
    assert bad_inv.status_code == 201
    assert bad_inv.json()["audit_status"] == "disputed"
    assert (
        client.post(
            f"/api/v1/freight/invoices/{bad_inv.json()['id']}/pay",
            headers=headers,
            json={"payment_reference": "ACH-BLOCK"},
        ).status_code
        == 422
    )

    report = client.get("/api/v1/freight/audit-report", headers=headers).json()
    assert report["total_invoices"] == 2
    assert report["paid_count"] == 1
    assert report["disputed_count"] == 1
    assert report["total_variance_amount"] == "270.00"
