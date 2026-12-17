"""Tests for Supplier Audits and Compliance Violation Escalation (PR #41)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Audit Org",
            "organization_slug": "audit-org",
            "admin_full_name": "Lead Auditor",
            "admin_email": "auditor@audit.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_supplier_audit_violation_risk_escalation_and_closure(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-AUD", "name": "Apex Foundry"},
    ).json()
    prof = client.post(
        "/api/v1/compliance/profiles",
        headers=headers,
        json={"supplier_id": sup["id"], "risk_classification": "low"},
    ).json()

    audit = client.post(
        "/api/v1/compliance/audits",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "audit_type": "on_site",
            "scheduled_date": "2026-12-17",
            "lead_auditor": "N. Takahashi",
        },
    )
    assert audit.status_code == 201
    aid = audit.json()["id"]

    # Record critical violation -> profile escalates to non_compliant + critical risk
    viol = client.post(
        "/api/v1/compliance/violations",
        headers=headers,
        json={
            "audit_id": aid,
            "supplier_id": sup["id"],
            "severity": "critical",
            "description": "Missing secondary chemical containment tray",
            "corrective_action": "Install containment bund before next shipment",
        },
    )
    assert viol.status_code == 201
    vid = viol.json()["id"]

    prof_after = client.get(f"/api/v1/compliance/profiles/{prof['id']}", headers=headers).json()
    assert prof_after["risk_classification"] == "critical"
    assert prof_after["compliance_status"] == "non_compliant"

    # Complete audit & verify violation closure
    upd_a = client.patch(
        f"/api/v1/compliance/audits/{aid}",
        headers=headers,
        json={"status": "completed", "score": "72.00", "findings_summary": "1 critical finding"},
    )
    assert upd_a.status_code == 200
    assert upd_a.json()["status"] == "completed"

    upd_v = client.patch(
        f"/api/v1/compliance/violations/{vid}",
        headers=headers,
        json={"status": "verified_closed"},
    )
    assert upd_v.status_code == 200
    assert upd_v.json()["status"] == "verified_closed"
