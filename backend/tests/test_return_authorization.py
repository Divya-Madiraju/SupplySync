"""Tests for Return Authorization, Reverse Shipment, Receipt, and Replacement (PR #44)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "RMA Auth Org",
            "organization_slug": "rma-auth-org",
            "admin_full_name": "Returns Mgr",
            "admin_email": "rm@rmaauth.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_rma_approval_reverse_shipment_receive_and_replacement(client: TestClient) -> None:
    headers = _auth_headers(client)

    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-RMA", "name": "Midwest Returns Center"},
    ).json()

    rma = client.post(
        "/api/v1/returns/rmas",
        headers=headers,
        json={
            "warehouse_id": wh["id"],
            "reason_code": "defective",
            "estimated_cost": "140.00",
            "items": [{"sku_snapshot": "SKU-DRV-10", "quantity_returned": 2}],
        },
    ).json()
    rid = rma["id"]

    app_res = client.post(
        f"/api/v1/returns/rmas/{rid}/approve",
        headers=headers,
        json={
            "create_return_shipment": True,
            "origin_name": "Seattle Customer",
            "destination_name": "Midwest Returns Center",
        },
    )
    assert app_res.status_code == 200, app_res.text
    assert app_res.json()["status"] == "in_transit"
    return_shp_id = app_res.json()["return_shipment_id"]
    assert return_shp_id is not None

    rec = client.post(f"/api/v1/returns/rmas/{rid}/receive", headers=headers)
    assert rec.status_code == 200
    assert rec.json()["status"] == "received"

    shp_after = client.get(f"/api/v1/shipments/{return_shp_id}", headers=headers).json()
    assert shp_after["status"] == "delivered"

    rep = client.post(
        f"/api/v1/returns/rmas/{rid}/replace",
        headers=headers,
        json={"origin_name": "Midwest Hub", "destination_name": "Seattle Customer", "actual_cost": "155.00"},
    )
    assert rep.status_code == 200
    assert rep.json()["status"] == "completed"
    assert rep.json()["items"][0]["disposition"] == "replace"
