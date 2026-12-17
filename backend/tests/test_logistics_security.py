"""Security, RBAC, Driver PII redaction, and Multi-Tenant Isolation tests for Phase 3 Logistics (PR #29)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register_org(client: TestClient, slug: str, email: str, name: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": name,
            "organization_slug": slug,
            "admin_full_name": "Admin User",
            "admin_email": email,
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _create_user_with_role(
    client: TestClient,
    admin_headers: dict[str, str],
    email: str,
    role_name: str,
) -> dict[str, str]:
    roles_res = client.get("/api/v1/organizations/roles", headers=admin_headers)
    assert roles_res.status_code == 200
    roles = {r["name"]: r["id"] for r in roles_res.json()}
    assert role_name in roles

    create_res = client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": email,
            "full_name": f"{role_name} User",
            "password": "UserPassword123!",
            "is_org_admin": False,
            "role_ids": [roles[role_name]],
        },
    )
    assert create_res.status_code == 201, create_res.text

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "UserPassword123!"},
    )
    assert login_res.status_code == 200, login_res.text
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def test_cross_tenant_logistics_isolation(client: TestClient) -> None:
    """Verify Org B cannot inspect, mutate, or list Org A logistics entities."""
    org_a = _register_org(client, "sec-alpha", "alpha@sec.example", "Alpha Logistics")
    org_b = _register_org(client, "sec-beta", "beta@sec.example", "Beta Logistics")
    headers_a = {"Authorization": f"Bearer {org_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {org_b['access_token']}"}

    # Org A creates entities across all Phase 3 submodules
    shp = client.post(
        "/api/v1/shipments",
        headers=headers_a,
        json={"origin_name": "Port Newark", "destination_name": "Chicago"},
    ).json()
    trn = client.post(
        "/api/v1/transportation/transporters",
        headers=headers_a,
        json={"code": "TRN-SEC", "name": "Alpha Carrier"},
    ).json()
    veh = client.post(
        "/api/v1/fleet/vehicles",
        headers=headers_a,
        json={
            "registration_number": "NJ-SEC-1",
            "make": "Volvo",
            "model": "VNL",
            "capacity_weight_kg": "15000",
            "capacity_volume_cbm": "55",
        },
    ).json()
    drv = client.post(
        "/api/v1/fleet/drivers",
        headers=headers_a,
        json={
            "employee_code": "DRV-SEC-1",
            "full_name": "Confidential Driver",
            "phone": "555-999-8888",
            "email": "drv@alpha.example",
            "license_number": "CDL-SECRET-001",
            "license_expiry_date": "2028-01-01",
        },
    ).json()
    rt = client.post(
        "/api/v1/routes",
        headers=headers_a,
        json={
            "route_code": "RT-SEC-1",
            "name": "Alpha Private Lane",
            "origin_name": "Newark",
            "origin_lat": 40.73,
            "origin_lng": -74.17,
            "destination_name": "Boston",
            "destination_lat": 42.36,
            "destination_lng": -71.05,
        },
    ).json()
    deliv = client.post(
        "/api/v1/deliveries",
        headers=headers_a,
        json={
            "shipment_id": shp["id"],
            "recipient_name": "Secret Client",
            "delivery_address": "100 Beacon St",
            "scheduled_date": "2026-12-22",
        },
    ).json()
    inv = client.post(
        "/api/v1/freight/invoices",
        headers=headers_a,
        json={
            "invoice_number": "FRT-SEC-99",
            "invoice_date": "2026-12-17",
            "due_date": "2027-01-16",
            "estimated_amount": "800.00",
            "billed_amount": "850.00",
        },
    ).json()

    # Org B cross-tenant GETs must return 404 (not found in Org B scope)
    assert client.get(f"/api/v1/shipments/{shp['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/shipments/{shp['id']}/tracking", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/transportation/transporters/{trn['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/fleet/vehicles/{veh['id']}/costs", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/fleet/drivers/{drv['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/routes/{rt['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/deliveries/{deliv['id']}", headers=headers_b).status_code == 404

    # Org B cross-tenant mutations must also be rejected (404)
    assert client.patch(
        f"/api/v1/shipments/{shp['id']}",
        headers=headers_b,
        json={"status": "dispatched"},
    ).status_code == 404
    assert client.post(f"/api/v1/routes/{rt['id']}/optimize", headers=headers_b).status_code == 404
    assert client.post(
        f"/api/v1/deliveries/{deliv['id']}/pod",
        headers=headers_b,
        json={"signed_by_name": "Attacker"},
    ).status_code == 404
    assert client.post(
        f"/api/v1/freight/invoices/{inv['id']}/pay",
        headers=headers_b,
        json={"payment_reference": "HIJACK"},
    ).status_code == 404

    # Org B lists contain zero Org A items
    assert client.get("/api/v1/shipments", headers=headers_b).json()["items"] == []
    assert client.get("/api/v1/transportation/transporters", headers=headers_b).json()["items"] == []
    assert client.get("/api/v1/fleet/drivers", headers=headers_b).json()["items"] == []
    assert client.get("/api/v1/deliveries", headers=headers_b).json()["items"] == []
    assert client.get("/api/v1/freight/invoices", headers=headers_b).json() == []
    assert client.get("/api/v1/freight/rates", headers=headers_b).json() == []


def test_logistics_rbac_boundaries_and_driver_pii_protection(client: TestClient) -> None:
    """Verify Read-Only Analyst & Warehouse Operator permissions across Phase 3 APIs."""
    org = _register_org(client, "rbac-logistics", "admin@rbaclog.example", "RBAC Logistics")
    admin_headers = {"Authorization": f"Bearer {org['access_token']}"}

    analyst_headers = _create_user_with_role(
        client, admin_headers, "analyst@rbaclog.example", "Read-Only Analyst"
    )
    wh_headers = _create_user_with_role(
        client, admin_headers, "wh@rbaclog.example", "Warehouse Operator"
    )

    # Admin creates a driver with sensitive PII
    drv = client.post(
        "/api/v1/fleet/drivers",
        headers=admin_headers,
        json={
            "employee_code": "DRV-PII-1",
            "full_name": "Jordan Blake",
            "phone": "312-555-0144",
            "email": "jordan.blake@rbaclog.example",
            "license_number": "CDL-88776655",
            "license_expiry_date": "2028-05-01",
        },
    ).json()
    assert drv["pii_redacted"] is False
    assert drv["license_number"] == "CDL-88776655"

    # Analyst can read logistics endpoints, but driver PII is redacted (no drivers:pii_read)
    assert client.get("/api/v1/shipments", headers=analyst_headers).status_code == 200
    assert client.get("/api/v1/logistics/dashboard", headers=analyst_headers).status_code == 200
    drv_list = client.get("/api/v1/fleet/drivers", headers=analyst_headers)
    assert drv_list.status_code == 200
    item = drv_list.json()["items"][0]
    assert item["pii_redacted"] is True
    assert item["license_number"] != "CDL-88776655"

    # Analyst is forbidden (403) from all logistics mutations
    assert client.post(
        "/api/v1/shipments",
        headers=analyst_headers,
        json={"origin_name": "A", "destination_name": "B"},
    ).status_code == 403
    assert client.post(
        "/api/v1/transportation/transporters",
        headers=analyst_headers,
        json={"code": "TRN-X", "name": "Nope"},
    ).status_code == 403
    assert client.post(
        "/api/v1/fleet/vehicles",
        headers=analyst_headers,
        json={
            "registration_number": "NO-1",
            "make": "Ford",
            "model": "Transit",
            "capacity_weight_kg": "2000",
            "capacity_volume_cbm": "12",
        },
    ).status_code == 403
    assert client.post(
        "/api/v1/routes",
        headers=analyst_headers,
        json={
            "route_code": "RT-X",
            "name": "No",
            "origin_name": "A",
            "origin_lat": 40.0,
            "origin_lng": -74.0,
            "destination_name": "B",
            "destination_lat": 41.0,
            "destination_lng": -75.0,
        },
    ).status_code == 403
    assert client.post(
        "/api/v1/deliveries",
        headers=analyst_headers,
        json={
            "recipient_name": "Denied",
            "delivery_address": "123 Elm",
            "scheduled_date": "2026-12-22",
        },
    ).status_code == 403
    assert client.post(
        "/api/v1/freight/rates",
        headers=analyst_headers,
        json={
            "rate_name": "Nope",
            "origin_region": "E",
            "destination_region": "W",
            "rate_per_km": "2.00",
        },
    ).status_code == 403

    # Warehouse Operator cannot perform freight or fleet writes
    assert client.post(
        "/api/v1/freight/invoices",
        headers=wh_headers,
        json={
            "invoice_number": "FRT-WH-1",
            "invoice_date": "2026-12-17",
            "due_date": "2027-01-16",
            "estimated_amount": "100.00",
            "billed_amount": "100.00",
        },
    ).status_code == 403
    assert client.post(
        "/api/v1/fleet/drivers",
        headers=wh_headers,
        json={
            "employee_code": "DRV-DENIED",
            "full_name": "Nope",
            "license_number": "X123",
            "license_expiry_date": "2028-01-01",
        },
    ).status_code == 403
