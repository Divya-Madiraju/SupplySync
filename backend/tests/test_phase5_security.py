"""Phase 5 Multi-Tenant Isolation & RBAC Authorization Verification (PR #75)."""

from __future__ import annotations

from datetime import date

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


def test_phase5_cross_tenant_isolation_and_rbac(client: TestClient) -> None:
    headers_a = _register_org(client, "p5-sec-a", "a@p5sec.example", "Alpha BI")
    headers_b = _register_org(client, "p5-sec-b", "b@p5sec.example", "Beta BI")

    # Seed Org A operational & intelligence records
    sup_a = client.post(
        "/api/v1/suppliers", headers=headers_a, json={"name": "Alpha Partner", "code": "SUP-P5A"}
    ).json()
    prod_a = client.post(
        "/api/v1/products", headers=headers_a, json={"sku": "SKU-P5A", "name": "Alpha Gear"}
    ).json()
    today = date.today().isoformat()
    po_item = {
        "product_id": prod_a["id"],
        "sku_snapshot": "SKU-P5A",
        "description": "Alpha Gear",
        "quantity_ordered": 10,
        "unit_price": "100.00",
    }
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers_a,
        json={"po_number": "PO-SEC-1", "supplier_id": sup_a["id"], "order_date": today, "items": [po_item]},
    )
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers_a,
        json={"po_number": "PO-SEC-2", "supplier_id": sup_a["id"], "order_date": today, "items": [po_item]},
    )

    client.post("/api/v1/analytics/snapshots", headers=headers_a, json={"snapshot_name": "Alpha Q4"})
    client.post(
        "/api/v1/intelligence/demand-forecast",
        headers=headers_a,
        json={"granularity": "weekly", "horizon_periods": 4},
    )
    scan_a = client.post("/api/v1/intelligence/anomalies/scan", headers=headers_a).json()
    assert len(scan_a["alerts"]) >= 1
    alert_a_id = scan_a["alerts"][0]["id"]

    client.post(
        "/api/v1/intelligence/sustainability",
        headers=headers_a,
        json={"report_name": "Alpha Carbon"},
    )

    # Tenant B must never see Org A analytics, snapshots, forecasts, anomalies, or sustainability reports
    assert client.get("/api/v1/analytics/snapshots", headers=headers_b).json() == []
    assert client.get("/api/v1/intelligence/demand-forecast", headers=headers_b).json() == []
    assert client.get("/api/v1/intelligence/delay-prediction", headers=headers_b).json() == []
    assert client.get("/api/v1/intelligence/supplier-risk", headers=headers_b).json() == []
    assert client.get("/api/v1/intelligence/anomalies", headers=headers_b).json() == []
    assert client.get("/api/v1/intelligence/sustainability", headers=headers_b).json() == []

    # Cross-tenant anomaly update must return 404
    cross_patch = client.patch(
        f"/api/v1/intelligence/anomalies/{alert_a_id}",
        headers=headers_b,
        json={"status": "resolved"},
    )
    assert cross_patch.status_code == 404

    # RBAC check: Warehouse Operator lacks analytics:read and analytics:write
    op_headers = _create_operator_headers(client, headers_a, "op@p5sec.example")
    for path in (
        "/api/v1/analytics/overview",
        "/api/v1/analytics/suppliers",
        "/api/v1/analytics/procurement",
        "/api/v1/analytics/inventory",
        "/api/v1/intelligence/demand-forecast",
        "/api/v1/intelligence/supply-chain-risk",
        "/api/v1/intelligence/inventory-optimization",
        "/api/v1/intelligence/procurement",
        "/api/v1/intelligence/anomalies",
        "/api/v1/intelligence/sustainability",
    ):
        assert client.get(path, headers=op_headers).status_code == 403

    assert (
        client.post(
            "/api/v1/intelligence/anomalies/scan",
            headers=op_headers,
        ).status_code
        == 403
    )
