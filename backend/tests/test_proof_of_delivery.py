"""Tests for Proof of Delivery (POD) and automatic Shipment delivery confirmation (PR #19)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "POD Org",
            "organization_slug": "pod-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@pod.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_proof_of_delivery_confirms_delivery_and_linked_shipment(client: TestClient) -> None:
    headers = _auth_headers(client)

    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"origin_name": "DC East", "destination_name": "Client Dock"},
    ).json()

    dlv = client.post(
        "/api/v1/deliveries",
        headers=headers,
        json={
            "shipment_id": shp["id"],
            "recipient_name": "Jordan Kim",
            "delivery_address": "100 Harbor Way",
            "scheduled_date": "2026-12-20",
            "total_units": 5,
        },
    ).json()

    pod = client.post(
        f"/api/v1/deliveries/{dlv['id']}/pod",
        headers=headers,
        json={
            "signed_by_name": "Jordan Kim",
            "signature_data": "sig:jordan-kim-2026",
            "condition_status": "intact",
            "latitude": 42.35,
            "longitude": -71.05,
            "is_simulated_gps": True,
        },
    )
    assert pod.status_code == 201
    assert pod.json()["signed_by_name"] == "Jordan Kim"

    # Duplicate POD rejected
    assert (
        client.post(
            f"/api/v1/deliveries/{dlv['id']}/pod",
            headers=headers,
            json={"signed_by_name": "Duplicate"},
        ).status_code
        == 409
    )

    # Linked delivery and shipment both marked delivered
    assert client.get(f"/api/v1/deliveries/{dlv['id']}", headers=headers).json()["status"] == "delivered"
    assert client.get(f"/api/v1/shipments/{shp['id']}", headers=headers).json()["status"] == "delivered"
