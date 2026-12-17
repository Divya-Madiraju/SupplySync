"""Tests for Supplier Quality Scoring and Quality Audit Reporting (PR #37)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Score Org",
            "organization_slug": "score-org",
            "admin_full_name": "QA Director",
            "admin_email": "qad@score.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_supplier_quality_scorecard_sync_and_audit_report(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-QSCORE", "name": "Global Alloy Foundry"},
    ).json()
    sid = sup["id"]

    # Inspection 1: 100 inspected, 95 accepted, 5 rejected
    i1 = client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={"supplier_id": sid, "inspected_quantity": 100, "accepted_quantity": 95, "rejected_quantity": 5},
    ).json()
    client.post(
        f"/api/v1/quality/inspections/{i1['id']}/defects",
        headers=headers,
        json={
            "defect_code": "DEF-DIM-1",
            "category": "dimensional",
            "severity": "major",
            "affected_quantity": 5,
            "description": "Tolerance variance on shaft diameter",
        },
    )

    # Inspection 2: 100 inspected, 100 accepted
    client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={"supplier_id": sid, "inspected_quantity": 100, "accepted_quantity": 100, "rejected_quantity": 0},
    )

    card = client.get(f"/api/v1/quality/suppliers/{sid}/scorecard", headers=headers)
    assert card.status_code == 200
    body = card.json()
    assert body["total_inspections"] == 2
    assert body["defect_rate_pct"] == "2.50"
    assert body["average_quality_score"] == "97.50"

    synced = client.post(f"/api/v1/quality/suppliers/{sid}/sync-scorecard", headers=headers)
    assert synced.status_code == 200

    sup_detail = client.get(f"/api/v1/suppliers/{sid}", headers=headers).json()
    assert len(sup_detail["performance_records"]) == 1
    assert sup_detail["performance_records"][0]["defect_rate_pct"] == "2.50"

    report = client.get("/api/v1/quality/audit-report", headers=headers)
    assert report.status_code == 200
    rep = report.json()
    assert rep["total_inspections"] == 2
    assert rep["accepted_inspections"] == 1
    assert rep["defects_by_category"]["dimensional"] == 1
