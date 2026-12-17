"""Tests for Goods & Quality Control Inspection Foundation (PR #35)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "QC Org",
            "organization_slug": "qc-org",
            "admin_full_name": "QA Lead",
            "admin_email": "qa@qc.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_incoming_goods_quality_inspection_with_checklist(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-QC", "name": "MedTech Components"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-QC-1", "name": "Sterile Vial Pack"},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-QC", "name": "Boston Hub"},
    ).json()

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-QC-100",
            "supplier_id": sup["id"],
            "warehouse_id": wh["id"],
            "order_date": "2026-12-17",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-QC-1",
                    "description": "Sterile Vial Pack",
                    "quantity_ordered": 100,
                    "unit_price": "10.00",
                }
            ],
        },
    ).json()

    insp = client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={
            "purchase_order_id": po["id"],
            "warehouse_id": wh["id"],
            "product_id": prod["id"],
            "lot_number": "LOT-QC-2026A",
            "inspected_quantity": 100,
            "accepted_quantity": 92,
            "rejected_quantity": 8,
            "checklist_items": [
                {
                    "criterion_name": "Seal Integrity",
                    "expected_spec": "No broken vacuum seals",
                    "observed_value": "92/100 intact",
                    "passed": False,
                }
            ],
        },
    )
    assert insp.status_code == 201, insp.text
    body = insp.json()
    assert body["disposition"] == "partially_accepted"
    assert body["quality_score"] == "92.00"
    assert body["supplier_id"] == sup["id"]
    assert len(body["checklist_items"]) == 1

    # Add follow-up checklist check
    chk = client.post(
        f"/api/v1/quality/inspections/{body['id']}/checklist",
        headers=headers,
        json={"criterion_name": "Label Verification", "passed": True},
    )
    assert chk.status_code == 201
