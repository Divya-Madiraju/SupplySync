"""Tests for Transportation & Logistics Analytics (PR #23)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Analytics Org",
            "organization_slug": "analytics-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@analytics.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_transportation_analytics_aggregation(client: TestClient) -> None:
    headers = _auth_headers(client)

    client.post(
        "/api/v1/transportation/transporters",
        headers=headers,
        json={"code": "TR-1", "name": "Summit Logistics", "base_rate_per_km": "2.00"},
    )
    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"origin_name": "Hub A", "destination_name": "Hub B", "carrier_name": "Summit Logistics"},
    ).json()
    client.patch(f"/api/v1/shipments/{shp['id']}", headers=headers, json={"status": "dispatched"})
    client.patch(f"/api/v1/shipments/{shp['id']}", headers=headers, json={"status": "delivered"})

    client.post(
        "/api/v1/freight/expenses",
        headers=headers,
        json={"expense_type": "fuel", "expense_date": "2026-12-17", "amount": "240.00"},
    )
    client.post(
        "/api/v1/freight/invoices",
        headers=headers,
        json={
            "invoice_number": "FI-A1",
            "invoice_date": "2026-12-17",
            "due_date": "2027-01-16",
            "estimated_amount": "500.00",
            "billed_amount": "500.00",
        },
    )

    analytics = client.get("/api/v1/logistics/analytics", headers=headers)
    assert analytics.status_code == 200
    body = analytics.json()
    assert body["total_shipments"] == 1
    assert body["delivered_shipments"] == 1
    assert body["on_time_delivery_pct"] == 100.0
    assert body["total_freight_billed"] == "500.00"
    assert body["total_transport_expenses"] == "240.00"
    assert body["transporter_performance"][0]["matched_shipments"] == 1

    # Add disputed freight invoice -> surfaces on logistics dashboard alerts
    client.post(
        "/api/v1/freight/invoices",
        headers=headers,
        json={
            "invoice_number": "FI-DISP",
            "invoice_date": "2026-12-17",
            "due_date": "2027-01-16",
            "estimated_amount": "500.00",
            "billed_amount": "750.00",
        },
    )
    dash = client.get("/api/v1/logistics/dashboard", headers=headers)
    assert dash.status_code == 200
    d_body = dash.json()
    assert d_body["disputed_freight_invoices"] == 1
    assert any(a["category"] == "freight_dispute" for a in d_body["attention_alerts"])
