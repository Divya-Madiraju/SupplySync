"""Tests for End-to-End Batch & Product Traceability (PR #56)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Traceability Org",
            "organization_slug": "traceability-org",
            "admin_full_name": "QA Lead",
            "admin_email": "trace@traceability.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_end_to_end_batch_origin_and_lineage_tracking(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "BioPharma Labs", "code": "SUP-TRC1", "country": "CH"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-TRC-1", "name": "Sterile Vial Pack", "requires_batch_tracking": True},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-TRC", "name": "Cold Hub Zurich"},
    ).json()
    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "origin_name": "Cold Hub Zurich",
            "destination_name": "Regional Hospital",
            "carrier_name": "MedFreight",
        },
    )
    assert shp.status_code == 201, shp.text
    shp_id = shp.json()["id"]
    shp_num = shp.json()["shipment_number"]

    batch = client.post(
        "/api/v1/traceability/batches",
        headers=headers,
        json={
            "batch_number": "BAT-2026-CH01",
            "lot_number": "LOT-CH-881",
            "product_id": prod["id"],
            "supplier_id": sup["id"],
            "warehouse_id": wh["id"],
            "origin_country": "CH",
            "origin_facility": "Basel Cleanroom 2",
            "manufactured_date": "2026-11-15",
            "expiry_date": "2027-11-15",
            "quantity_produced": 500,
        },
    )
    assert batch.status_code == 201, batch.text
    batch_id = batch.json()["id"]
    assert len(batch.json()["events"]) == 1

    ev1 = client.post(
        f"/api/v1/traceability/batches/{batch_id}/events",
        headers=headers,
        json={
            "stage": "dispatched",
            "location_name": "Regional Distribution Gate",
            "warehouse_id": wh["id"],
            "shipment_id": shp_id,
            "notes": "Loaded onto temperature-controlled trailer",
        },
    )
    assert ev1.status_code == 201
    assert len(ev1.json()["events"]) == 2

    lineage = client.get(f"/api/v1/traceability/batches/{batch_id}/lineage", headers=headers)
    assert lineage.status_code == 200
    body = lineage.json()
    assert body["product_sku"] == "SKU-TRC-1"
    assert body["supplier_name"] == "BioPharma Labs"
    assert body["warehouse_name"] == "Cold Hub Zurich"
    assert shp_num in body["linked_shipments"]
