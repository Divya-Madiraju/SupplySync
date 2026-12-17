"""Tests for disposal workflows and reverse logistics analytics (PR #47)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Disposal Org",
            "organization_slug": "disposal-org",
            "admin_full_name": "Returns Lead",
            "admin_email": "lead@disposal.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_disposal_workflow_and_reverse_logistics_analytics(client: TestClient) -> None:
    headers = _auth_headers(client)

    rma = client.post(
        "/api/v1/returns/rmas",
        headers=headers,
        json={
            "return_type": "customer_return",
            "reason_code": "damaged_in_transit",
            "estimated_cost": "180.00",
            "items": [
                {
                    "sku_snapshot": "SKU-SCRAP-9",
                    "quantity_returned": 4,
                    "condition_reported": "unusable",
                }
            ],
        },
    )
    assert rma.status_code == 201
    rma_id = rma.json()["id"]
    item_id = rma.json()["items"][0]["id"]

    disposal = client.post(
        "/api/v1/returns/disposals",
        headers=headers,
        json={
            "rma_id": rma_id,
            "return_item_id": item_id,
            "disposal_method": "recycle",
            "quantity": 4,
            "disposal_cost": "60.00",
            "salvage_value": "15.00",
            "notes": "Certified e-waste recycler batch",
        },
    )
    assert disposal.status_code == 201, disposal.text
    disp_id = disposal.json()["id"]
    assert disposal.json()["status"] == "pending"

    completed = client.post(
        f"/api/v1/returns/disposals/{disp_id}/complete", headers=headers
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["disposed_at"] is not None

    analytics = client.get("/api/v1/returns/analytics", headers=headers)
    assert analytics.status_code == 200
    body = analytics.json()
    assert body["total_rmas"] == 1
    assert body["total_disposal_cost"] == "60.00"
    assert body["total_salvage_value"] == "15.00"
    assert body["return_rate_by_reason"]["damaged_in_transit"] == 1
    assert body["dispositions"]["dispose"] == 4
