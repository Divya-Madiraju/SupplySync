"""Tests for Procurement Budget Utilization and Financial Overview Report (PR #55)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Budget Org",
            "organization_slug": "budget-org",
            "admin_full_name": "CFO",
            "admin_email": "cfo@budget.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_budget_utilization_and_financial_overview_report(client: TestClient) -> None:
    headers = _auth_headers(client)

    b = client.post(
        "/api/v1/finance/budgets",
        headers=headers,
        json={
            "fiscal_year": 2026,
            "department": "Global Logistics",
            "allocated_amount": "100000.00",
            "committed_amount": "25000.00",
            "spent_amount": "35000.00",
        },
    )
    assert b.status_code == 201, b.text
    b_data = b.json()
    assert b_data["remaining_amount"] == "40000.00"
    assert b_data["utilization_percent"] == "60.00"

    report = client.get("/api/v1/finance/report", headers=headers)
    assert report.status_code == 200
    r_data = report.json()
    assert r_data["total_budget_allocated"] == "100000.00"
    assert r_data["total_budget_spent"] == "35000.00"
    assert len(r_data["budgets"]) == 1
