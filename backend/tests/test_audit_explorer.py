"""Tests for Enterprise Audit Explorer, retention analytics, CSV safety, and RBAC (PR #100)."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import AuditLog


def _register(client: TestClient, slug: str, email: str) -> tuple[dict[str, str], str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Org {slug}",
            "organization_slug": slug,
            "admin_full_name": f"Admin {slug}",
            "admin_email": email,
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    body = res.json()
    return (
        {"Authorization": f"Bearer {body['access_token']}"},
        body["organization"]["id"],
        body["user"]["id"],
    )


def test_audit_explorer_filtering_detail_analytics_csv_safety_and_tenant_isolation(
    client: TestClient, db_session: Session
) -> None:
    h1, org1, user1 = _register(client, "audit-alpha", "audita@example.com")
    h2, org2, user2 = _register(client, "audit-beta", "auditb@example.com")

    # Create natural domain activity plus an adversarial payload in audit_logs to verify CSV formula neutralization
    sup_res = client.post(
        "/api/v1/suppliers",
        headers=h1,
        json={"code": "SUP-AUD-1", "name": "Formula Co", "country": "US"},
    )
    assert sup_res.status_code == 201

    now = datetime.now(timezone.utc)
    adversarial_row = AuditLog(
        organization_id=org1,
        actor_user_id=user1,
        action="=CMD('calc')",
        entity_type="supplier",
        entity_id="=SUM(1,2)",
        details={"formula": "+1+1", "note": "@EVIL"},
        notes="-1+2;danger",
        ip_address="\t127.0.0.1",
        created_at=now - timedelta(days=10),
    )
    other_org_row = AuditLog(
        organization_id=org2,
        actor_user_id=user2,
        action="secret.other_tenant",
        entity_type="organization",
        entity_id=org2,
        created_at=now,
    )
    db_session.add(adversarial_row)
    db_session.add(other_org_row)
    db_session.commit()

    # 1. Filtered list queries (tenant scoped)
    filtered = client.get(
        "/api/v1/organizations/audit-logs",
        headers=h1,
        params={"entity_type": "supplier", "actor_user_id": user1, "q": "Formula"},
    )
    assert filtered.status_code == 200
    items = filtered.json()["items"]
    assert len(items) >= 1
    assert all(row["organization_id"] == org1 for row in items)
    assert all(row["entity_type"] == "supplier" for row in items)

    # Verify tenant 1 never sees tenant 2 events
    all_t1 = client.get("/api/v1/organizations/audit-logs", headers=h1, params={"q": "secret.other_tenant"})
    assert all_t1.status_code == 200
    assert all_t1.json()["meta"]["total_items"] == 0

    # Date range filter around 10 days ago picks up adversarial_row
    old_date = (now - timedelta(days=10)).date().isoformat()
    date_filtered = client.get(
        "/api/v1/organizations/audit-logs",
        headers=h1,
        params={"start_date": old_date, "end_date": old_date},
    )
    assert date_filtered.status_code == 200
    assert any(r["id"] == adversarial_row.id for r in date_filtered.json()["items"])

    # 2. Detail retrieval + cross-tenant 404
    detail_ok = client.get(f"/api/v1/organizations/audit-logs/{adversarial_row.id}", headers=h1)
    assert detail_ok.status_code == 200
    assert detail_ok.json()["id"] == adversarial_row.id

    detail_cross = client.get(f"/api/v1/organizations/audit-logs/{other_org_row.id}", headers=h1)
    assert detail_cross.status_code == 404

    # 3. Retention & activity analytics
    analytics = client.get("/api/v1/organizations/audit-logs/analytics", headers=h1)
    assert analytics.status_code == 200
    ab = analytics.json()
    assert ab["total_events"] >= 3
    assert ab["retention"]["organization_id"] == org1
    assert ab["retention"]["immutability_mode"] == "append_only_enforced_by_api"
    assert len(ab["actions_breakdown"]) >= 1
    assert len(ab["entity_types_breakdown"]) >= 1

    # 4. CSV export with headers, injection neutralization, and self-audited audit.exported event
    export_res = client.get("/api/v1/organizations/audit-logs/export", headers=h1)
    assert export_res.status_code == 200
    assert "text/csv" in export_res.headers["content-type"]
    assert export_res.headers["x-organization-id"] == org1
    assert export_res.headers["x-export-generated-at"]

    parsed_rows = list(csv.DictReader(io.StringIO(export_res.text)))
    assert len(parsed_rows) >= 3
    # Ensure no cross-tenant event leaked into CSV
    assert all(r["organization_id"] == org1 for r in parsed_rows)
    adv_csv = next(r for r in parsed_rows if r["audit_id"] == adversarial_row.id)
    assert adv_csv["action"].startswith("'=")
    assert adv_csv["entity_id"].startswith("'=")
    assert adv_csv["notes"].startswith("'-")
    assert adv_csv["ip_address"].startswith("'\t")

    # Export action itself must be recorded in immutable audit trail
    exported_logs = client.get(
        "/api/v1/organizations/audit-logs",
        headers=h1,
        params={"action": "audit.exported"},
    )
    assert exported_logs.status_code == 200
    assert exported_logs.json()["meta"]["total_items"] == 1


def test_audit_explorer_rbac_enforcement(client: TestClient) -> None:
    h_admin, _org_id, _admin_id = _register(client, "audit-rbac", "auditr@example.com")
    roles = client.get("/api/v1/organizations/roles", headers=h_admin).json()
    wh_role = next(r for r in roles if r["name"] == "Warehouse Operator")

    created = client.post(
        "/api/v1/organizations/users",
        headers=h_admin,
        json={
            "email": "wh_aud@example.com",
            "full_name": "WH Operator",
            "password": "Password123!",
            "role_ids": [wh_role["id"]],
        },
    )
    assert created.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={
            "organization_slug": "audit-rbac",
            "email": "wh_aud@example.com",
            "password": "Password123!",
        },
    )
    assert login.status_code == 200
    h_wh = {"Authorization": f"Bearer {login.json()['access_token']}"}

    for path in (
        "/api/v1/organizations/audit-logs",
        "/api/v1/organizations/audit-logs/analytics",
        "/api/v1/organizations/audit-logs/export",
        "/api/v1/organizations/audit-logs/nonexistent-id",
    ):
        assert client.get(path, headers=h_wh).status_code == 403
