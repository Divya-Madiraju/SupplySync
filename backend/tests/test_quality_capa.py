"""Tests for Corrective Action Request (CAPA) Workflows (PR #38)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "CAPA Org",
            "organization_slug": "capa-org",
            "admin_full_name": "Quality Lead",
            "admin_email": "lead@capa.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_capa_lifecycle_linked_to_inspection_and_defect(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-CAPA", "name": "Precision Molding Inc"},
    ).json()
    insp = client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={"supplier_id": sup["id"], "inspected_quantity": 40, "accepted_quantity": 30, "rejected_quantity": 10},
    ).json()
    defect = client.post(
        f"/api/v1/quality/inspections/{insp['id']}/defects",
        headers=headers,
        json={
            "defect_code": "DEF-CRACK-01",
            "category": "functional",
            "severity": "critical",
            "affected_quantity": 10,
            "description": "Housing stress fractures observed",
        },
    ).json()

    capa = client.post(
        "/api/v1/quality/capa",
        headers=headers,
        json={
            "inspection_id": insp["id"],
            "defect_id": defect["id"],
            "supplier_id": sup["id"],
            "title": "Reinforce injection mold cooling cycle",
            "priority": "critical",
            "root_cause_analysis": "Rapid quench created internal micro-fractures",
            "action_plan": "Extend annealing soak by 12 minutes and re-qualify next lot",
            "due_date": "2026-12-30",
        },
    )
    assert capa.status_code == 201, capa.text
    cid = capa.json()["id"]
    assert capa.json()["status"] == "open"

    closed = client.patch(
        f"/api/v1/quality/capa/{cid}",
        headers=headers,
        json={"status": "closed"},
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"
    assert closed.json()["verified_at"] is not None
