"""Tests for Contract Approval Workflows and RBAC Enforcement (PR #32)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register_admin(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Approval Org",
            "organization_slug": "approval-org",
            "admin_full_name": "Legal Approver",
            "admin_email": "approver@approval.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_contract_submit_reject_resubmit_approve_and_rbac(client: TestClient) -> None:
    admin_headers = _register_admin(client)

    roles = {
        r["name"]: r["id"]
        for r in client.get("/api/v1/organizations/roles", headers=admin_headers).json()
    }
    client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": "buyer@approval.example",
            "full_name": "Procurement Specialist",
            "password": "Password123!",
            "is_org_admin": False,
            "role_ids": [roles["Procurement Specialist"]],
        },
    )
    buyer_token = client.post(
        "/api/v1/auth/login",
        json={"email": "buyer@approval.example", "password": "Password123!"},
    ).json()["access_token"]
    buyer_headers = {"Authorization": f"Bearer {buyer_token}"}

    sup = client.post(
        "/api/v1/suppliers",
        headers=buyer_headers,
        json={"code": "SUP-APR", "name": "Nordic Steel Corp"},
    ).json()

    contract = client.post(
        "/api/v1/contracts",
        headers=buyer_headers,
        json={
            "supplier_id": sup["id"],
            "contract_number": "MSA-APR-01",
            "title": "Steel Supply Contract",
            "start_date": "2026-01-01",
            "end_date": "2027-01-01",
            "contract_value": "250000.00",
        },
    ).json()
    cid = contract["id"]
    assert contract["approval_status"] == "draft"

    # Submit for approval
    sub = client.post(f"/api/v1/contracts/{cid}/submit", headers=buyer_headers)
    assert sub.status_code == 200
    assert sub.json()["approval_status"] == "pending_approval"

    # Procurement Specialist lacks contracts:approve -> 403
    denied = client.post(f"/api/v1/contracts/{cid}/approve", headers=buyer_headers)
    assert denied.status_code == 403

    # Approver rejects with feedback
    rej = client.post(
        f"/api/v1/contracts/{cid}/reject",
        headers=admin_headers,
        json={"reason": "Missing indemnity cap clause"},
    )
    assert rej.status_code == 200
    assert rej.json()["approval_status"] == "rejected"

    # Resubmit and approve
    resub = client.post(f"/api/v1/contracts/{cid}/submit", headers=buyer_headers)
    assert resub.status_code == 200

    app_res = client.post(
        f"/api/v1/contracts/{cid}/approve",
        headers=admin_headers,
        json={"decision_notes": "Indemnity addendum verified"},
    )
    assert app_res.status_code == 200
    body = app_res.json()
    assert body["approval_status"] == "approved"
    assert body["status"] == "active"
    assert body["approved_by_user_id"] is not None
