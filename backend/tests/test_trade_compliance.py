"""Tests for International Trade Compliance Screening (PR #51)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Trade Screening Org",
            "organization_slug": "trade-screening-org",
            "admin_full_name": "Compliance Officer",
            "admin_email": "screen@trade.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_trade_compliance_screening_blocks_hold(client: TestClient) -> None:
    headers = _auth_headers(client)

    tr = client.post(
        "/api/v1/trade/shipments",
        headers=headers,
        json={
            "direction": "export",
            "origin_country": "US",
            "destination_country": "SG",
            "hs_code": "8542.31",
            "declared_value": "120000.00",
        },
    )
    assert tr.status_code == 201
    trade_id = tr.json()["id"]

    blocked = client.post(
        f"/api/v1/trade/shipments/{trade_id}/compliance-check",
        headers=headers,
        json={
            "screening_type": "dual_use_hs",
            "jurisdiction": "BIS-EAR",
            "result": "blocked",
            "notes": "Requires export license confirmation",
        },
    )
    assert blocked.status_code == 201
    assert blocked.json()["result"] == "blocked"

    trade_after = client.get(f"/api/v1/trade/shipments/{trade_id}", headers=headers)
    assert trade_after.status_code == 200
    assert trade_after.json()["customs_status"] == "inspection_hold"

    checks = client.get(f"/api/v1/trade/shipments/{trade_id}/compliance-checks", headers=headers)
    assert checks.status_code == 200
    assert len(checks.json()) == 1
