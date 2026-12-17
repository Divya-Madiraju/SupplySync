"""Tests for Product Recall Initiation, Batch Quarantine, Notifications, and Resolution (PR #57)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Recall Org",
            "organization_slug": "recall-org",
            "admin_full_name": "Safety Director",
            "admin_email": "safety@recall.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_product_recall_quarantines_batches_notifies_warehouses_and_resolves(
    client: TestClient,
) -> None:
    headers = _auth_headers(client)

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-RCL-1", "name": "Infant Electrolyte Bottle"},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-RCL", "name": "West Coast Hub"},
    ).json()
    batch = client.post(
        "/api/v1/traceability/batches",
        headers=headers,
        json={
            "batch_number": "BAT-RCL-99",
            "product_id": prod["id"],
            "warehouse_id": wh["id"],
            "origin_country": "US",
            "quantity_produced": 250,
        },
    ).json()

    recall = client.post(
        "/api/v1/traceability/recalls",
        headers=headers,
        json={
            "title": "Seal Integrity Advisory - Batch BAT-RCL-99",
            "product_id": prod["id"],
            "severity": "class_i",
            "reason": "Tamper-evident cap torque deviation detected during QA audit",
            "batch_ids": [batch["id"]],
        },
    )
    assert recall.status_code == 201, recall.text
    r_data = recall.json()
    recall_id = r_data["id"]
    assert r_data["status"] == "quarantine_active"
    assert len(r_data["affected_batches"]) == 1
    assert len(r_data["notifications"]) == 1

    # Linked batch must now reflect recalled status
    batch_after = client.get(f"/api/v1/traceability/batches/{batch['id']}", headers=headers).json()
    assert batch_after["status"] == "recalled"

    # Dispatch customer notification & resolve recall
    notified = client.post(
        f"/api/v1/traceability/recalls/{recall_id}/notifications",
        headers=headers,
        json={
            "recipient_type": "customer",
            "recipient_name": "Regional Retail Chain",
            "channel": "email",
        },
    )
    assert notified.status_code == 201
    assert len(notified.json()["notifications"]) == 2

    resolved = client.post(
        f"/api/v1/traceability/recalls/{recall_id}/resolve",
        headers=headers,
        json={"resolution_summary": "All 250 units quarantined and verified isolated."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
