"""Repair and refurbishment order workflow tests (PR #46)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Repair Refurb Org",
            "organization_slug": "repair-refurb-org",
            "admin_full_name": "Repair Tech",
            "admin_email": "tech@repair.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_repair_refurbish_and_restock_workflow(client: TestClient) -> None:
    headers = _auth_headers(client)

    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"name": "Refurb Depot", "code": "WH-RPR"},
    )
    assert wh.status_code == 201
    wh_id = wh.json()["id"]

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-RPR-1", "name": "Servo Motor"},
    )
    assert prod.status_code == 201
    prod_id = prod.json()["id"]

    rma = client.post(
        "/api/v1/returns/rmas",
        headers=headers,
        json={
            "warehouse_id": wh_id,
            "return_type": "warranty_claim",
            "reason_code": "defective",
            "estimated_cost": "100.00",
            "items": [
                {
                    "product_id": prod_id,
                    "sku_snapshot": "SKU-RPR-1",
                    "quantity_returned": 2,
                    "condition_reported": "defective",
                }
            ],
        },
    )
    assert rma.status_code == 201
    rma_id = rma.json()["id"]
    item_id = rma.json()["items"][0]["id"]

    create_order = client.post(
        "/api/v1/returns/repairs",
        headers=headers,
        json={
            "rma_id": rma_id,
            "return_item_id": item_id,
            "work_type": "refurbish",
            "quantity": 2,
            "repair_cost": "75.00",
            "restock_on_complete": True,
            "notes": "Replace bearing and recalibrate",
        },
    )
    assert create_order.status_code == 201, create_order.text
    repair_id = create_order.json()["id"]
    assert create_order.json()["status"] == "queued"

    started = client.post(f"/api/v1/returns/repairs/{repair_id}/start", headers=headers)
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"

    completed = client.post(
        f"/api/v1/returns/repairs/{repair_id}/complete",
        headers=headers,
        json={"outcome": "refurbished", "repair_cost": "85.00", "notes": "Passed bench QA"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["repair_cost"] == "85.00"

    inv = client.get("/api/v1/inventory", headers=headers, params={"warehouse_id": wh_id})
    assert inv.status_code == 200
    matched = [i for i in inv.json()["items"] if i["product_id"] == prod_id]
    assert matched and matched[0]["quantity_on_hand"] == 2

    rma_after = client.get(f"/api/v1/returns/rmas/{rma_id}", headers=headers)
    assert rma_after.status_code == 200
    assert rma_after.json()["actual_cost"] == "85.00"

    listed = client.get("/api/v1/returns/repairs", headers=headers, params={"rma_id": rma_id})
    assert listed.status_code == 200
    assert len(listed.json()) == 1
