"""Tests for Contract Expiry Alerts and Renewal Automation (PR #34)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Renewal Org",
            "organization_slug": "renewal-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@renewal.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_contract_expiry_alerts_and_renewal_carries_slas(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-REN", "name": "Horizon Packaging"},
    ).json()

    start = (date.today() - timedelta(days=340)).isoformat()
    expiring_end = (date.today() + timedelta(days=15)).isoformat()
    new_end = (date.today() + timedelta(days=380)).isoformat()

    contract = client.post(
        "/api/v1/contracts",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "contract_number": "MSA-REN-2026",
            "title": "Packaging Master Agreement",
            "start_date": start,
            "end_date": expiring_end,
            "contract_value": "120000.00",
            "auto_renew": True,
        },
    ).json()
    cid = contract["id"]

    client.post(f"/api/v1/contracts/{cid}/submit", headers=headers)
    client.post(f"/api/v1/contracts/{cid}/approve", headers=headers)

    client.post(
        f"/api/v1/contracts/{cid}/slas",
        headers=headers,
        json={"metric_name": "Fill Rate", "metric_type": "fill_rate", "target_value": "98.00"},
    )

    exp = client.get("/api/v1/contracts/expiring?within_days=30", headers=headers)
    assert exp.status_code == 200
    alerts = exp.json()
    assert len(alerts) == 1
    assert alerts[0]["contract_id"] == cid

    ren = client.post(
        f"/api/v1/contracts/{cid}/renew",
        headers=headers,
        json={
            "new_end_date": new_end,
            "new_contract_value": "135000.00",
            "renewal_notes": "Extended 1 year with CPI adjustment",
        },
    )
    assert ren.status_code == 201, ren.text
    renewed = ren.json()
    assert renewed["parent_contract_id"] == cid
    assert renewed["status"] == "active"
    assert len(renewed["slas"]) == 1

    old_detail = client.get(f"/api/v1/contracts/{cid}", headers=headers).json()
    assert old_detail["status"] == "renewed"
