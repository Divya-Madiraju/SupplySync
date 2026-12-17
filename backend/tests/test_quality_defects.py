"""Tests for Quality Defect Classification & Non-Conformance Management (PR #36)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Defect Org",
            "organization_slug": "defect-org",
            "admin_full_name": "QA Engineer",
            "admin_email": "qa@defect.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_defect_classification_quarantine_and_ncr_lifecycle(client: TestClient) -> None:
    headers = _auth_headers(client)

    insp = client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={"inspected_quantity": 50, "accepted_quantity": 45, "rejected_quantity": 5},
    ).json()
    iid = insp["id"]

    defect = client.post(
        f"/api/v1/quality/inspections/{iid}/defects",
        headers=headers,
        json={
            "defect_code": "DEF-CONTAM-01",
            "category": "contamination",
            "severity": "critical",
            "affected_quantity": 5,
            "quarantine_required": True,
            "description": "Foreign particulate found inside sealed primary pouch",
        },
    )
    assert defect.status_code == 201, defect.text
    did = defect.json()["id"]
    assert defect.json()["non_conformance_status"] == "open"

    # Filter critical defects
    listed = client.get("/api/v1/quality/defects?severity=critical", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # Contain and close NCR
    upd = client.patch(
        f"/api/v1/quality/defects/{did}",
        headers=headers,
        json={"non_conformance_status": "closed", "root_cause": "Supplier cleanroom HEPA seal failure"},
    )
    assert upd.status_code == 200
    assert upd.json()["non_conformance_status"] == "closed"
