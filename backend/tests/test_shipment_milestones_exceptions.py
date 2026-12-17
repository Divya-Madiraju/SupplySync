"""Tests for Shipment Milestones and Exception Management (PR #11)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Milestone Org",
            "organization_slug": "milestone-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@milestone.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_shipment_milestones_and_exception_lifecycle(client: TestClient) -> None:
    headers = _auth_headers(client)
    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={"origin_name": "Rotterdam", "destination_name": "Dallas Hub"},
    ).json()

    # Add planned milestone
    m1 = client.post(
        f"/api/v1/shipments/{shp['id']}/milestones",
        headers=headers,
        json={
            "sequence_order": 1,
            "milestone_name": "Customs Clearance",
            "milestone_type": "customs_clearance",
            "location_name": "Houston Port",
            "planned_at": "2026-12-10T10:00:00Z",
        },
    )
    assert m1.status_code == 201

    # Completing after planned_at automatically marks delayed
    upd = client.patch(
        f"/api/v1/shipments/milestones/{m1.json()['id']}",
        headers=headers,
        json={"status": "completed", "actual_at": "2026-12-11T14:00:00Z"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "delayed"

    # High-severity exception flags shipment delayed
    exc = client.post(
        f"/api/v1/shipments/{shp['id']}/exceptions",
        headers=headers,
        json={
            "exception_type": "customs_hold",
            "severity": "high",
            "description": "Missing phytosanitary certificate",
        },
    )
    assert exc.status_code == 201
    assert client.get(f"/api/v1/shipments/{shp['id']}", headers=headers).json()["status"] == "delayed"

    # Resolve exception
    resolved = client.patch(
        f"/api/v1/shipments/exceptions/{exc.json()['id']}/resolve",
        headers=headers,
        json={"resolution_notes": "Certificate uploaded and cleared by broker"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
