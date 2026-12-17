"""Tests for Freight Rate Cards, Cost Estimation, and Transportation Expenses (PR #21)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Freight Org",
            "organization_slug": "freight-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@freight.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_freight_rate_estimation_and_expenses(client: TestClient) -> None:
    headers = _auth_headers(client)

    rate = client.post(
        "/api/v1/freight/rates",
        headers=headers,
        json={
            "rate_name": "Midwest Road FTL",
            "origin_region": "Midwest",
            "destination_region": "Northeast",
            "transport_mode": "road",
            "base_fee": "150.00",
            "rate_per_km": "2.00",
            "rate_per_kg": "0.05",
            "fuel_surcharge_pct": "10.00",
        },
    )
    assert rate.status_code == 201

    est = client.post(
        "/api/v1/freight/estimate",
        headers=headers,
        json={
            "freight_rate_id": rate.json()["id"],
            "distance_km": "500.00",
            "weight_kg": "1000.00",
            "toll_amount": "45.00",
        },
    )
    assert est.status_code == 200
    body = est.json()
    # base=150, dist=1000, weight=50 => freight_sub=1200; fuel=10% => 120; tolls=45 => total=1365
    assert body["estimated_total_cost"] == "1365.00"
    assert body["cost_per_km"] == "2.73"

    exp = client.post(
        "/api/v1/freight/expenses",
        headers=headers,
        json={
            "expense_type": "toll",
            "expense_date": "2026-12-17",
            "amount": "45.00",
            "distance_km": "500.00",
            "notes": "I-80 Turnpike tolls",
        },
    )
    assert exp.status_code == 201
