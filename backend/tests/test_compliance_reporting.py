"""Tests for Compliance Dashboard & Executive Reporting (PR #42)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "CompDash Org",
            "organization_slug": "compdash-org",
            "admin_full_name": "Chief Compliance",
            "admin_email": "cco@compdash.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_compliance_dashboard_aggregates_profiles_certs_and_violations(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-CD", "name": "Nordic Bio"},
    ).json()

    client.post(
        "/api/v1/compliance/rules",
        headers=headers,
        json={"rule_code": "R-01", "title": "GDPR/ISO Baseline", "jurisdiction": "GLOBAL"},
    )
    client.post(
        "/api/v1/compliance/profiles",
        headers=headers,
        json={"supplier_id": sup["id"]},
    )
    client.post(
        "/api/v1/compliance/certifications",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "certification_name": "ISO 9001",
            "issuing_body": "SGS",
            "certificate_number": "SGS-9001",
            "issued_date": (date.today() - timedelta(days=340)).isoformat(),
            "expiry_date": (date.today() + timedelta(days=25)).isoformat(),
        },
    )
    client.post(
        "/api/v1/compliance/violations",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "severity": "critical",
            "description": "Missing hazard safety ledger",
        },
    )

    dash = client.get("/api/v1/compliance/dashboard", headers=headers)
    assert dash.status_code == 200
    body = dash.json()
    assert body["total_profiles"] == 1
    assert body["non_compliant_profiles"] == 1
    assert body["active_rules"] == 1
    assert body["expiring_certifications_60d"] == 1
    assert body["open_violations"] == 1
    assert body["critical_violations"] == 1
