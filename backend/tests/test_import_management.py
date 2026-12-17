"""Tests for Import Management and Customs Duty Estimation (PR #48)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Global Trade Org",
            "organization_slug": "global-trade-org",
            "admin_full_name": "Trade Officer",
            "admin_email": "officer@trade.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_import_shipment_duty_estimation_and_clearance(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "Shenzhen Components Ltd", "code": "SUP-SZ1", "country": "CN"},
    )
    assert sup.status_code == 201
    sup_id = sup.json()["id"]

    imp = client.post(
        "/api/v1/trade/shipments",
        headers=headers,
        json={
            "direction": "import",
            "supplier_id": sup_id,
            "origin_country": "CN",
            "destination_country": "US",
            "port_of_loading": "Yantian Port",
            "port_of_discharge": "Port of Long Beach",
            "incoterm": "CIF",
            "hs_code": "8542.31.00",
            "declared_value": "50000.00",
            "duty_rate_percent": "7.50",
            "other_charges_amount": "650.00",
            "broker_name": "Pacific Customs Brokers",
        },
    )
    assert imp.status_code == 201, imp.text
    data = imp.json()
    trade_id = data["id"]
    assert data["trade_number"].startswith("IMP-")
    assert data["estimated_duty_amount"] == "3750.00"
    assert len(data["milestones"]) == 1
    assert data["milestones"][0]["milestone_code"] == "DOSSIER_CREATED"

    cleared = client.post(
        f"/api/v1/trade/shipments/{trade_id}/milestones",
        headers=headers,
        json={
            "milestone_code": "CLEARANCE_RELEASED",
            "location": "Long Beach CBP Entry",
            "notes": "Entry summary verified internally",
        },
    )
    assert cleared.status_code == 201
    assert cleared.json()["customs_status"] == "cleared"
    assert len(cleared.json()["milestones"]) == 2
