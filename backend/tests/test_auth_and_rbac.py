"""Tests for multi-tenant authentication, RBAC permissions, token rotation, and tenant isolation."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register_org(client: TestClient, slug: str, email: str, name: str = "Acme Logistics") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": name,
            "organization_slug": slug,
            "industry": "Manufacturing",
            "country": "United States",
            "base_currency": "USD",
            "timezone": "UTC",
            "admin_full_name": "Admin User",
            "admin_email": email,
            "admin_password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_organization_registration_login_refresh_and_logout(client: TestClient) -> None:
    reg = _register_org(client, "acme-global", "admin@acme.com")
    assert reg["organization"]["slug"] == "acme-global"
    assert reg["user"]["is_org_admin"] is True
    assert "suppliers:write" in reg["permissions"]

    # Duplicate slug rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Duplicate",
            "organization_slug": "acme-global",
            "admin_full_name": "Other",
            "admin_email": "other@acme.com",
            "admin_password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409

    # Login with wrong password fails
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@acme.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Login succeeds
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@acme.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    tokens = login.json()

    # /auth/me returns current user
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "admin@acme.com"

    # Refresh rotates token
    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    # Old refresh token cannot be reused
    reuse = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reuse.status_code == 401

    # Logout revokes active refresh token
    out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert out.status_code == 204
    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401


def test_rbac_enforcement_and_tenant_isolation(client: TestClient) -> None:
    org_a = _register_org(client, "org-alpha", "alpha@org.com", "Alpha Corp")
    org_b = _register_org(client, "org-beta", "beta@org.com", "Beta Corp")
    headers_a = {"Authorization": f"Bearer {org_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {org_b['access_token']}"}

    # Fetch roles for Org A and find Read-Only Analyst
    roles_res = client.get("/api/v1/organizations/roles", headers=headers_a)
    assert roles_res.status_code == 200
    roles = {r["name"]: r["id"] for r in roles_res.json()}
    assert "Read-Only Analyst" in roles

    # Create non-admin analyst user in Org A
    create_user_res = client.post(
        "/api/v1/organizations/users",
        headers=headers_a,
        json={
            "email": "analyst@alpha.com",
            "full_name": "Analyst Alpha",
            "password": "AnalystPassword123!",
            "job_title": "Supply Analyst",
            "is_org_admin": False,
            "role_ids": [roles["Read-Only Analyst"]],
        },
    )
    assert create_user_res.status_code == 201
    analyst_id = create_user_res.json()["id"]

    # Analyst logs in and attempts admin-only action (users:write -> 403)
    analyst_login = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@alpha.com", "password": "AnalystPassword123!"},
    ).json()
    analyst_headers = {"Authorization": f"Bearer {analyst_login['access_token']}"}

    denied = client.post(
        "/api/v1/organizations/roles",
        headers=analyst_headers,
        json={"name": "Unauthorized Role", "permission_codes": ["org:read"]},
    )
    assert denied.status_code == 403

    # Org B admin cannot modify Org A's user (tenant isolation -> 404)
    cross_tenant = client.patch(
        f"/api/v1/organizations/users/{analyst_id}",
        headers=headers_b,
        json={"full_name": "Tampered Name"},
    )
    assert cross_tenant.status_code == 404

    # Audit log contains registration & user creation events scoped to Org A only
    audit_a = client.get("/api/v1/organizations/audit-logs", headers=headers_a)
    assert audit_a.status_code == 200
    actions_a = [item["action"] for item in audit_a.json()["items"]]
    assert "user.created" in actions_a
    assert "organization.registered" in actions_a
