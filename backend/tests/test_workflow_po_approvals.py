"""Tests for Purchase Order Workflow Integration & Status Synchronization (PR #84)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_purchase_order_workflow_submit_return_approve_and_reject(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "PO Flow Org",
            "organization_slug": "po-flow-org",
            "admin_full_name": "Admin",
            "admin_email": "poadmin@example.com",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    admin_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Enable two-step workflow >= 10000
    assert (
        client.post(
            "/api/v1/workflows/definitions",
            headers=admin_headers,
            json={
                "entity_type": "purchase_order",
                "name": "PO Dual Approval",
                "min_amount_for_two_step": "10000.00",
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
            "email": "buyer@poflow.example",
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
            "email": "director@poflow.example",
            "full_name": "Director",
            "password": "DirectorPassword123!",
            "is_org_admin": False,
            "role_ids": [roles["Supply Chain Manager"]],
        },
    )

    buyer_headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'buyer@poflow.example', 'password': 'BuyerPassword123!'}).json()['access_token']}"
    }
    director_headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'director@poflow.example', 'password': 'DirectorPassword123!'}).json()['access_token']}"
    }

    sup = client.post(
        "/api/v1/suppliers",
        headers=buyer_headers,
        json={"code": "SUP-WF-1", "name": "Workflow Steel Corp"},
    )
    assert sup.status_code == 201
    sup_id = sup.json()["id"]

    # High-value PO ($15,000 -> requires 2 levels)
    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=buyer_headers,
        json={
            "po_number": "PO-WF-100",
            "supplier_id": sup_id,
            "order_date": "2026-12-20",
            "items": [
                {
                    "sku_snapshot": "STL-01",
                    "description": "Steel Beam",
                    "quantity_ordered": 150,
                    "unit_price": "100.00",
                }
            ],
        },
    )
    assert po.status_code == 201
    po_id = po.json()["id"]
    assert po.json()["status"] == "pending_approval"

    sub = client.post(
        f"/api/v1/workflows/purchase-orders/{po_id}/submit",
        headers=buyer_headers,
        json={"comment": "Ready for review"},
    )
    assert sub.status_code == 200
    assert sub.json()["current_state"] == "pending_level_1"
    assert sub.json()["required_levels"] == 2
    assert (
        client.get(f"/api/v1/procurement/purchase-orders/{po_id}", headers=buyer_headers).json()[
            "status"
        ]
        == "pending_approval"
    )

    # Buyer cannot approve
    assert (
        client.post(
            f"/api/v1/workflows/purchase-orders/{po_id}/approve",
            headers=buyer_headers,
            json={"comment": "Self approve attempt"},
        ).status_code
        == 403
    )

    # Director returns PO for revision -> PO goes back to draft
    ret = client.post(
        f"/api/v1/workflows/purchase-orders/{po_id}/return",
        headers=director_headers,
        json={"comment": "Verify delivery window"},
    )
    assert ret.status_code == 200
    assert ret.json()["current_state"] == "returned_for_revision"
    assert (
        client.get(f"/api/v1/procurement/purchase-orders/{po_id}", headers=buyer_headers).json()[
            "status"
        ]
        == "draft"
    )

    # Resubmit and complete L1 + L2 approval
    assert (
        client.post(
            f"/api/v1/workflows/purchase-orders/{po_id}/submit",
            headers=buyer_headers,
            json={"comment": "Verified delivery window"},
        ).json()["current_state"]
        == "pending_level_1"
    )
    l1 = client.post(
        f"/api/v1/workflows/purchase-orders/{po_id}/approve",
        headers=director_headers,
        json={"comment": "L1 OK"},
    )
    assert l1.status_code == 200
    assert l1.json()["current_state"] == "pending_level_2"

    l2 = client.post(
        f"/api/v1/workflows/purchase-orders/{po_id}/approve",
        headers=admin_headers,
        json={"comment": "Final executive OK"},
    )
    assert l2.status_code == 200
    assert l2.json()["current_state"] == "approved"
    po_after = client.get(f"/api/v1/procurement/purchase-orders/{po_id}", headers=buyer_headers).json()
    assert po_after["status"] == "approved"
    assert po_after["approved_by_user_id"] is not None

    # Second PO rejected path
    po2 = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=buyer_headers,
        json={
            "po_number": "PO-WF-101",
            "supplier_id": sup_id,
            "order_date": "2026-12-21",
            "items": [
                {
                    "sku_snapshot": "STL-02",
                    "description": "Washers",
                    "quantity_ordered": 10,
                    "unit_price": "50.00",
                }
            ],
        },
    ).json()
    client.post(f"/api/v1/workflows/purchase-orders/{po2['id']}/submit", headers=buyer_headers)
    rej = client.post(
        f"/api/v1/workflows/purchase-orders/{po2['id']}/reject",
        headers=director_headers,
        json={"comment": "Out of budget"},
    )
    assert rej.status_code == 200
    assert rej.json()["current_state"] == "rejected"
    assert (
        client.get(f"/api/v1/procurement/purchase-orders/{po2['id']}", headers=buyer_headers).json()[
            "status"
        ]
        == "rejected"
    )
