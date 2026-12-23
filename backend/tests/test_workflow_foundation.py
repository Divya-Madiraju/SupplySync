"""Tests for Approval Workflow State Machine, Two-Step Thresholds & Segregation of Duties (PR #83)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Workflow Org",
            "organization_slug": "workflow-org",
            "admin_full_name": "Workflow Admin",
            "admin_email": "wf@example.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_workflow_two_step_threshold_return_and_distinct_approvers(client: TestClient) -> None:
    admin_headers = _auth_headers(client)

    # Configure strict 2-step workflow >= 10,000 requiring distinct approvers
    def_res = client.post(
        "/api/v1/workflows/definitions",
        headers=admin_headers,
        json={
            "entity_type": "purchase_order",
            "name": "Dual Signoff PO Policy",
            "min_amount_for_two_step": "10000.00",
            "require_distinct_approvers": True,
        },
    )
    assert def_res.status_code == 201

    # Create a Procurement Specialist to submit & a second Supply Chain Manager to approve
    roles = {
        r["name"]: r["id"]
        for r in client.get("/api/v1/organizations/roles", headers=admin_headers).json()
    }
    client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": "requester@workflow.example",
            "full_name": "Buyer",
            "password": "BuyerPassword123!",
            "is_org_admin": False,
            "role_ids": [roles["Procurement Specialist"]],
        },
    )
    client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": "approver@workflow.example",
            "full_name": "Director",
            "password": "DirectorPassword123!",
            "is_org_admin": False,
            "role_ids": [roles["Supply Chain Manager"]],
        },
    )

    # Specialist doesn't have automation:write -> Admin or Manager starts or submits
    req_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "requester@workflow.example", "password": "BuyerPassword123!"},
    ).json()["access_token"]
    req_headers = {"Authorization": f"Bearer {req_tok}"}

    app_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "approver@workflow.example", "password": "DirectorPassword123!"},
    ).json()["access_token"]
    app_headers = {"Authorization": f"Bearer {app_tok}"}

    # Approver submits a $15,000 PO workflow (requires 2 levels)
    inst_res = client.post(
        "/api/v1/workflows/instances",
        headers=app_headers,
        json={
            "entity_type": "purchase_order",
            "entity_id": "po-uuid-1",
            "entity_reference": "PO-HIGH-15K",
            "amount_snapshot": "15000.00",
        },
    )
    assert inst_res.status_code == 201
    inst_id = inst_res.json()["id"]
    assert inst_res.json()["required_levels"] == 2
    assert inst_res.json()["current_state"] == "pending_level_1"

    # Self-approval blocked by segregation of duties
    self_app = client.post(
        f"/api/v1/workflows/instances/{inst_id}/transition",
        headers=app_headers,
        json={"action": "approve"},
    )
    assert self_app.status_code == 403

    # Requester lacks approve permission -> 403
    no_perm = client.post(
        f"/api/v1/workflows/instances/{inst_id}/transition",
        headers=req_headers,
        json={"action": "approve"},
    )
    assert no_perm.status_code == 403

    # Admin completes Level 1 -> Level 2 -> Approved
    l1 = client.post(
        f"/api/v1/workflows/instances/{inst_id}/transition",
        headers=admin_headers,
        json={"action": "approve", "comment": "Budget verified"},
    )
    assert l1.status_code == 200
    assert l1.json()["current_state"] == "pending_level_2"

    l2 = client.post(
        f"/api/v1/workflows/instances/{inst_id}/transition",
        headers=admin_headers,
        json={"action": "approve", "comment": "Final VP approval"},
    )
    assert l2.status_code == 200
    assert l2.json()["current_state"] == "approved"
    assert len(l2.json()["actions"]) == 3

    # Terminal state cannot transition further -> 422
    after_done = client.post(
        f"/api/v1/workflows/instances/{inst_id}/transition",
        headers=admin_headers,
        json={"action": "reject"},
    )
    assert after_done.status_code == 422
