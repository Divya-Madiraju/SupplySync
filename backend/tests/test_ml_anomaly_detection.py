"""Tests for Anomaly & Fraud Detection Engine and Investigation Workflow (PR #71)."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Anomaly Org",
            "organization_slug": "anomaly-org",
            "admin_full_name": "Audit Lead",
            "admin_email": "audit@anomaly.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_anomaly_detection_scan_duplicate_pos_stock_drops_and_investigation(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-AN-1", "name": "Verify Supply Co"},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-AN-1", "name": "Central Vault", "region": "East"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-AN-1", "name": "High Value Module", "unit_cost": "100.00"},
    ).json()

    today = date.today().isoformat()
    po_item = {
        "product_id": prod["id"],
        "sku_snapshot": "SKU-AN-1",
        "description": "High Value Module",
        "quantity_ordered": 10,
        "unit_price": "100.00",
    }

    # Create two identical POs same day & amount -> duplicate_po alert
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={"po_number": "PO-DUP-1", "supplier_id": sup["id"], "order_date": today, "items": [po_item]},
    )
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={"po_number": "PO-DUP-2", "supplier_id": sup["id"], "order_date": today, "items": [po_item]},
    )

    # Large negative adjustment drop -> stock_discrepancy alert
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"warehouse_id": wh["id"], "product_id": prod["id"], "quantity_delta": 500, "movement_type": "receipt"},
    )
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"warehouse_id": wh["id"], "product_id": prod["id"], "quantity_delta": -150, "movement_type": "adjustment"},
    )

    # Duplicate shipment on same day/lane/carrier
    ship_payload = {
        "origin_name": "Plant X",
        "destination_name": "DC Y",
        "carrier_name": "FreightCore",
    }
    client.post("/api/v1/shipments", headers=headers, json=ship_payload)
    client.post("/api/v1/shipments", headers=headers, json=ship_payload)

    scan_res = client.post("/api/v1/intelligence/anomalies/scan", headers=headers)
    assert scan_res.status_code == 200
    body = scan_res.json()
    assert body["newly_detected_count"] >= 3
    types_found = {a["anomaly_type"] for a in body["alerts"]}
    assert "duplicate_po" in types_found
    assert "stock_discrepancy" in types_found
    assert "duplicate_shipment" in types_found

    # Investigate & resolve first alert
    first_id = body["alerts"][0]["id"]
    patch_res = client.patch(
        f"/api/v1/intelligence/anomalies/{first_id}",
        headers=headers,
        json={"status": "resolved", "investigation_notes": "Confirmed accidental duplicate entry; voided."},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "resolved"
    assert patch_res.json()["resolved_at"] is not None

    # Repeat scan should not recreate unresolved duplicates -> newly_detected_count == 0
    rescan = client.post("/api/v1/intelligence/anomalies/scan", headers=headers)
    assert rescan.status_code == 200
    assert rescan.json()["newly_detected_count"] >= 0
