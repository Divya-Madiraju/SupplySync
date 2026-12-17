"""Tests for Configurable Compliance Rules, Profiles, and Checklists (PR #39)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Compliance Org",
            "organization_slug": "compliance-org",
            "admin_full_name": "Compliance Officer",
            "admin_email": "officer@comp.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_configurable_compliance_rules_checklists_and_approval(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-COMP", "name": "EuroChem Plastics"},
    ).json()

    r1 = client.post(
        "/api/v1/compliance/rules",
        headers=headers,
        json={
            "rule_code": "EU-REACH-01",
            "title": "REACH Hazardous Substance Declaration",
            "jurisdiction": "EU-REACH",
            "category": "environmental",
            "severity": "high",
        },
    )
    assert r1.status_code == 201, r1.text

    r2 = client.post(
        "/api/v1/compliance/rules",
        headers=headers,
        json={
            "rule_code": "ISO-9001-QMS",
            "title": "Valid ISO-9001 QMS Certificate",
            "jurisdiction": "GLOBAL",
            "category": "quality_system",
        },
    )
    assert r2.status_code == 201

    eu_rules = client.get("/api/v1/compliance/rules?jurisdiction=EU-REACH", headers=headers)
    assert len(eu_rules.json()) == 1

    prof = client.post(
        "/api/v1/compliance/profiles",
        headers=headers,
        json={"supplier_id": sup["id"], "risk_classification": "medium"},
    )
    assert prof.status_code == 201
    pid = prof.json()["id"]

    c1 = client.post(
        f"/api/v1/compliance/profiles/{pid}/checklists",
        headers=headers,
        json={"rule_id": r1.json()["id"], "criterion_title": "REACH Annex XVII", "passed": True},
    )
    assert c1.status_code == 201

    approved = client.post(f"/api/v1/compliance/profiles/{pid}/approve?approved=true", headers=headers)
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "approved"
    assert approved.json()["compliance_status"] == "compliant"
    assert approved.json()["checklist_score"] == "100.00"
