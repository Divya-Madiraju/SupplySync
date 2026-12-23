"""Tests for Supplier Contract Approval Workflow Integration & Audit Events (PR #85)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_contract_workflow_approval_return_and_reject(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Contract Flow Org",
            "organization_slug": "contract-flow-org",
            "admin_full_name": "Admin",
            "admin_email": "cadmin@example.com",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    admin_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    assert (
        client.post(
            "/api/v1/workflows/definitions",
            headers=admin_headers,
            json={
                "entity_type": "supplier_contract",
                "name": "Strategic Contract Dual Approval",
                "min_amount_for_two_step": "50000.00",
                "require_distinct_approvers": True,
            },
        ).status_code
        == 201
    )

    roles = {
        r["name"]: r["id"]
        for r in client.get("/api/v1/organizations/roles", headers=admin_headers).json()
    }
    client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": "spec@cflow.example",
            "full_name": "Specialist",
            "password": "SpecPassword123!",
            "is_org_admin": False,
            "role_ids": [roles["Procurement Specialist"]],
        },
    )
    client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": "mgr@cflow.example",
            "full_name": "Manager",
            "password": "MgrPassword123!",
            "is_org_admin": False,
            "role_ids": [roles["Supply Chain Manager"]],
        },
    )

    spec_headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'spec@cflow.example', 'password': 'SpecPassword123!'}).json()['access_token']}"
    }
    mgr_headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'mgr@cflow.example', 'password': 'MgrPassword123!'}).json()['access_token']}"
    }

    sup = client.post(
        "/api/v1/suppliers",
        headers=spec_headers,
        json={"code": "SUP-CTR-1", "name": "Global Alloy Partners"},
    ).json()

    ctr = client.post(
        "/api/v1/contracts",
        headers=spec_headers,
        json={
            "supplier_id": sup["id"],
            "contract_number": "MSA-WF-2026-01",
            "title": "Master Raw Materials Agreement",
            "start_date": "2026-01-01",
            "end_date": "2027-12-31",
            "contract_value": "120000.00",
        },
    )
    assert ctr.status_code == 201
    ctr_id = ctr.json()["id"]
    assert ctr.json()["approval_status"] == "draft"

    sub = client.post(
        f"/api/v1/workflows/contracts/{ctr_id}/submit",
        headers=spec_headers,
        json={"comment": "Legal review ready"},
    )
    assert sub.status_code == 200
    assert sub.json()["current_state"] == "pending_level_1"
    assert sub.json()["required_levels"] == 2

    # Specialist lacks approval authority
    assert (
        client.post(
            f"/api/v1/workflows/contracts/{ctr_id}/approve",
            headers=spec_headers,
        ).status_code
        == 403
    )

    # Manager approves Level 1 -> moves to Level 2
    l1 = client.post(
        f"/api/v1/workflows/contracts/{ctr_id}/approve",
        headers=mgr_headers,
        json={"comment": "Commercials approved"},
    )
    assert l1.status_code == 200
    assert l1.json()["current_state"] == "pending_level_2"

    # Admin completes Level 2 -> Contract becomes approved & active
    l2 = client.post(
        f"/api/v1/workflows/contracts/{ctr_id}/approve",
        headers=admin_headers,
        json={"comment": "Executive countersignature"},
    )
    assert l2.status_code == 200
    assert l2.json()["current_state"] == "approved"

    ctr_after = client.get(f"/api/v1/contracts/{ctr_id}", headers=spec_headers).json()
    assert ctr_after["approval_status"] == "approved"
    assert ctr_after["status"] == "active"
    assert any(ev["event_type"] == "workflow_approved" for ev in ctr_after["audit_events"])

    # Lower-value second contract -> return then reject
    ctr2 = client.post(
        "/api/v1/contracts",
        headers=spec_headers,
        json={
            "supplier_id": sup["id"],
            "contract_number": "NDA-WF-2026-02",
            "title": "Mutual NDA",
            "category": "nda",
            "start_date": "2026-02-01",
            "end_date": "2027-02-01",
            "contract_value": "5000.00",
        },
    ).json()
    client.post(f"/api/v1/workflows/contracts/{ctr2['id']}/submit", headers=spec_headers)
    rej = client.post(
        f"/api/v1/workflows/contracts/{ctr2['id']}/reject",
        headers=mgr_headers,
        json={"comment": "Indemnity clause incomplete"},
    )
    assert rej.status_code == 200
    assert rej.json()["current_state"] == "rejected"
    assert (
        client.get(f"/api/v1/contracts/{ctr2['id']}", headers=spec_headers).json()[
            "approval_status"
        ]
        == "rejected"
    )
