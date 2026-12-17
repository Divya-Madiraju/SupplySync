"""Tests for Export Management, International Suppliers, and Trade Analytics (PR #49)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Export Logistics Org",
            "organization_slug": "export-logistics-org",
            "admin_full_name": "Export Director",
            "admin_email": "director@export.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_export_workflow_international_suppliers_and_analytics(client: TestClient) -> None:
    headers = _auth_headers(client)

    intl_sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "Hamburg Precision GmbH", "code": "SUP-DE1", "country": "Germany", "currency": "EUR"},
    )
    assert intl_sup.status_code == 201
    sup_id = intl_sup.json()["id"]

    exp = client.post(
        "/api/v1/trade/exports",
        headers=headers,
        json={
            "supplier_id": sup_id,
            "origin_country": "US",
            "destination_country": "DE",
            "port_of_loading": "Port of Savannah",
            "port_of_discharge": "Port of Hamburg",
            "incoterm": "CIF",
            "hs_code": "8479.89.94",
            "declared_value": "80000.00",
            "duty_rate_percent": "2.50",
            "other_charges_amount": "1200.00",
        },
    )
    assert exp.status_code == 201, exp.text
    exp_body = exp.json()
    assert exp_body["direction"] == "export"
    assert exp_body["trade_number"].startswith("EXP-")
    assert exp_body["estimated_duty_amount"] == "2000.00"

    hold = client.post(
        f"/api/v1/trade/shipments/{exp_body['id']}/milestones",
        headers=headers,
        json={"milestone_code": "CUSTOMS_HOLD", "location": "Hamburg Terminal 3"},
    )
    assert hold.status_code == 201
    assert hold.json()["customs_status"] == "inspection_hold"

    release = client.patch(
        f"/api/v1/trade/shipments/{exp_body['id']}/status",
        headers=headers,
        json={"customs_status": "released", "notes": "Commercial invoice verified"},
    )
    assert release.status_code == 200
    assert release.json()["customs_status"] == "released"

    exports_list = client.get("/api/v1/trade/exports", headers=headers)
    assert exports_list.status_code == 200
    assert exports_list.json()["meta"]["total_items"] == 1

    intl_list = client.get("/api/v1/trade/international-suppliers", headers=headers)
    assert intl_list.status_code == 200
    assert len(intl_list.json()) == 1
    assert intl_list.json()[0]["trade_count"] == 1

    analytics = client.get("/api/v1/trade/analytics", headers=headers)
    assert analytics.status_code == 200
    a_body = analytics.json()
    assert a_body["export_count"] == 1
    assert a_body["cleared_count"] == 1
    assert a_body["total_landed_charges"] == "3200.00"
    assert a_body["corridors"]["US->DE"] == 1
    assert "no direct government" in a_body["clearance_source_note"].lower()
