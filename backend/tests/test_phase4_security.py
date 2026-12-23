"""Phase 4 Multi-Tenant Isolation & RBAC Authorization Verification (PR #60)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register_org(client: TestClient, slug: str, email: str, name: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": name,
            "organization_slug": slug,
            "admin_full_name": f"{name} Admin",
            "admin_email": email,
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_operator_headers(client: TestClient, admin_headers: dict[str, str], email: str) -> dict[str, str]:
    roles_res = client.get("/api/v1/organizations/roles", headers=admin_headers)
    assert roles_res.status_code == 200
    roles = {r["name"]: r["id"] for r in roles_res.json()}
    role_id = roles["Warehouse Operator"]

    create_res = client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": email,
            "full_name": "Warehouse Operator User",
            "password": "OperatorPassword123!",
            "is_org_admin": False,
            "role_ids": [role_id],
        },
    )
    assert create_res.status_code == 201, create_res.text

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "OperatorPassword123!"},
    )
    assert login_res.status_code == 200
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def test_phase4_cross_tenant_isolation_and_rbac(client: TestClient) -> None:
    headers_a = _register_org(client, "p4-sec-a", "a@p4sec.example", "Alpha Enterprise")
    headers_b = _register_org(client, "p4-sec-b", "b@p4sec.example", "Beta Enterprise")

    # Seed Tenant A Phase 4 entities across all modules
    sup_a = client.post(
        "/api/v1/suppliers", headers=headers_a, json={"name": "Alpha Vendor", "code": "SUP-A1"}
    ).json()
    prod_a = client.post(
        "/api/v1/products", headers=headers_a, json={"sku": "SKU-A1", "name": "Alpha Unit"}
    ).json()
    contract_a = client.post(
        "/api/v1/contracts",
        headers=headers_a,
        json={
            "supplier_id": sup_a["id"],
            "contract_number": "CTR-SEC-A1",
            "title": "Alpha Master SLA",
            "category": "master_supply",
            "start_date": "2026-01-01",
            "end_date": "2027-01-01",
            "contract_value": "50000.00",
        },
    )
    assert contract_a.status_code == 201, contract_a.text
    contract_a = contract_a.json()
    insp_a = client.post(
        "/api/v1/quality/inspections",
        headers=headers_a,
        json={
            "supplier_id": sup_a["id"],
            "product_id": prod_a["id"],
            "inspected_quantity": 10,
            "accepted_quantity": 10,
            "rejected_quantity": 0,
        },
    )
    assert insp_a.status_code == 201, insp_a.text
    insp_a = insp_a.json()
    rma_a = client.post(
        "/api/v1/returns/rmas",
        headers=headers_a,
        json={
            "reason_code": "defective",
            "items": [{"sku_snapshot": "SKU-A1", "quantity_returned": 1}],
        },
    ).json()
    trade_a = client.post(
        "/api/v1/trade/shipments",
        headers=headers_a,
        json={"direction": "import", "origin_country": "DE", "destination_country": "US"},
    ).json()
    batch_a = client.post(
        "/api/v1/traceability/batches",
        headers=headers_a,
        json={"product_id": prod_a["id"], "batch_number": "BAT-A1", "quantity_produced": 50},
    ).json()
    recall_a = client.post(
        "/api/v1/traceability/recalls",
        headers=headers_a,
        json={
            "title": "Alpha Recall",
            "product_id": prod_a["id"],
            "reason": "Safety verification",
            "batch_ids": [batch_a["id"]],
        },
    ).json()
    pay_a = client.post(
        "/api/v1/finance/payments",
        headers=headers_a,
        json={"amount": "250.00", "payment_method": "ach", "scheduled_date": "2026-12-30"},
    ).json()

    # Cross-tenant isolation: Org B must receive 404 on every Tenant A resource
    assert client.get(f"/api/v1/contracts/{contract_a['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/quality/inspections/{insp_a['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/returns/rmas/{rma_a['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/trade/shipments/{trade_a['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/traceability/batches/{batch_a['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/traceability/recalls/{recall_a['id']}", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/finance/payments/{pay_a['id']}/approve", headers=headers_b).status_code == 404

    # RBAC check: Warehouse Operator cannot approve contracts/payments or mutate distribution network
    op_headers = _create_operator_headers(client, headers_a, "op@p4sec.example")
    assert (
        client.post(f"/api/v1/contracts/{contract_a['id']}/approve", headers=op_headers).status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/finance/payments/{pay_a['id']}/approve", headers=op_headers).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/network/zones",
            headers=op_headers,
            json={"zone_code": "Z-DENY", "name": "Denied", "region": "NA"},
        ).status_code
        == 403
    )
