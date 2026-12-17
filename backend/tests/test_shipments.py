"""Integration tests for Shipment Management Foundation (PR #9)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, slug: str = "shp-org") -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Org {slug}",
            "organization_slug": slug,
            "admin_full_name": "Admin",
            "admin_email": f"admin@{slug}.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_shipment_creation_from_po_grn_transitions_and_documents(client: TestClient) -> None:
    headers = _auth_headers(client, "shp-alpha")
    headers_other = _auth_headers(client, "shp-beta")

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-SHP", "name": "Nordic Freight Suppliers"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SHP-SKU-1", "name": "Turbine Bearing", "unit_cost": "80.00"},
    ).json()
    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-SHP-01",
            "supplier_id": sup["id"],
            "order_date": "2026-12-17",
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SHP-SKU-1",
                    "description": "Turbine Bearing",
                    "quantity_ordered": 15,
                    "unit_price": "80.00",
                }
            ],
        },
    ).json()
    client.post(f"/api/v1/procurement/purchase-orders/{po['id']}/approve", headers=headers)

    # Create shipment from PO
    shp_res = client.post(
        f"/api/v1/shipments/from-purchase-order/{po['id']}",
        headers=headers,
        json={
            "origin_name": "Hamburg Port Terminal",
            "destination_name": "Chicago DC",
            "carrier_name": "Atlas Line",
            "priority": "high",
        },
    )
    assert shp_res.status_code == 201
    shp = shp_res.json()
    assert shp["shipment_number"].startswith("SHP-")
    assert shp["status"] == "allocated"
    assert len(shp["items"]) == 1
    assert shp["items"][0]["quantity_shipped"] == 15

    # Attach BOL document
    doc_res = client.post(
        f"/api/v1/shipments/{shp['id']}/documents",
        headers=headers,
        json={
            "document_type": "bol",
            "document_number": "BOL-9981",
            "title": "Ocean Bill of Lading",
        },
    )
    assert doc_res.status_code == 201

    # Invalid direct draft->delivered style jump rejected (allocated -> delivered invalid)
    bad_transition = client.patch(
        f"/api/v1/shipments/{shp['id']}",
        headers=headers,
        json={"status": "delivered"},
    )
    assert bad_transition.status_code == 422

    # Valid transition allocated -> dispatched -> in_transit -> delivered
    assert client.patch(f"/api/v1/shipments/{shp['id']}", headers=headers, json={"status": "dispatched"}).status_code == 200
    assert client.patch(f"/api/v1/shipments/{shp['id']}", headers=headers, json={"status": "in_transit"}).status_code == 200
    done = client.patch(f"/api/v1/shipments/{shp['id']}", headers=headers, json={"status": "delivered"})
    assert done.status_code == 200
    assert done.json()["actual_delivery_at"] is not None

    # Create manual draft shipment and cancel it
    manual = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "origin_name": "Origin A",
            "destination_name": "Dest B",
            "priority": "normal",
        },
    ).json()
    cancelled = client.post(
        f"/api/v1/shipments/{manual['id']}/cancel",
        headers=headers,
        json={"reason": "Customer postponed order"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # Tenant isolation check
    assert client.get(f"/api/v1/shipments/{shp['id']}", headers=headers_other).status_code == 404
