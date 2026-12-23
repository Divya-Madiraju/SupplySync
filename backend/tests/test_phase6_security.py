"""Security, Tenant Isolation, SSRF & RBAC Matrix Tests for Phase 6 (PR #93)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register(client: TestClient, slug: str, email: str) -> dict[str, str]:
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
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_phase6_tenant_isolation_rbac_and_webhook_ssrf(client: TestClient) -> None:
    org_a_headers = _register(client, "sec6-alpha", "sec6a@example.com")
    org_b_headers = _register(client, "sec6-beta", "sec6b@example.com")

    # Create a Read-Only Analyst inside Org A
    roles_a = {
        r["name"]: r["id"]
        for r in client.get("/api/v1/organizations/roles", headers=org_a_headers).json()
    }
    client.post(
        "/api/v1/organizations/users",
        headers=org_a_headers,
        json={
            "email": "analyst@sec6a.example",
            "full_name": "Read Only Analyst",
            "password": "AnalystPassword123!",
            "is_org_admin": False,
            "role_ids": [roles_a["Read-Only Analyst"]],
        },
    )
    analyst_headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'analyst@sec6a.example', 'password': 'AnalystPassword123!'}).json()['access_token']}"
    }

    # Unauthenticated calls must return 401
    assert client.get("/api/v1/automation/observability").status_code == 401
    assert client.get("/api/v1/metrics").status_code == 401
    assert client.get("/api/v1/monitoring/rules").status_code == 401

    # Seed Org A resources across AlertRule, Webhook, Notification, Workflow, Job, Report
    rule = client.post(
        "/api/v1/monitoring/rules",
        headers=org_a_headers,
        json={
            "name": "Org A Stock Rule",
            "domain": "inventory",
            "metric_key": "low_stock_gap",
            "operator": "gt",
            "threshold_value": 0,
            "severity": "high",
        },
    )
    assert rule.status_code == 201
    rule = rule.json()

    wh = client.post(
        "/api/v1/notifications/webhooks",
        headers=org_a_headers,
        json={"name": "Org A Hook", "url": "https://hooks.sec6.example.com/ingest"},
    ).json()

    notif = client.post(
        "/api/v1/notifications",
        headers=org_a_headers,
        json={
            "domain": "inventory",
            "severity": "high",
            "title": "Tenant A Private Alert",
            "message": "Confidential org A message",
            "channels": ["in_app"],
        },
    ).json()

    wf = client.post(
        "/api/v1/workflows/instances",
        headers=org_a_headers,
        json={
            "entity_type": "purchase_order",
            "entity_id": "po-sec-a",
            "entity_reference": "PO-SEC-A",
            "amount_snapshot": "5000.00",
        },
    ).json()

    job = client.post(
        "/api/v1/automation/jobs",
        headers=org_a_headers,
        json={"job_type": "evaluate_alert_rules", "payload": {}},
    ).json()

    rep = client.post(
        "/api/v1/automation/reports",
        headers=org_a_headers,
        json={"name": "Org A Private Report", "report_type": "executive_kpi", "cadence": "daily"},
    ).json()
    run = client.post(f"/api/v1/automation/reports/{rep['id']}/run", headers=org_a_headers).json()

    # 1. Cross-tenant isolation: Org B cannot read or mutate Org A resources
    assert client.patch(f"/api/v1/monitoring/rules/{rule['id']}", headers=org_b_headers, json={"is_enabled": False}).status_code == 404
    assert client.delete(f"/api/v1/monitoring/rules/{rule['id']}", headers=org_b_headers).status_code == 404
    assert client.delete(f"/api/v1/notifications/webhooks/{wh['id']}", headers=org_b_headers).status_code == 404
    assert client.post(f"/api/v1/notifications/{notif['id']}/read", headers=org_b_headers).status_code == 404
    assert client.get(f"/api/v1/workflows/instances/{wf['id']}", headers=org_b_headers).status_code == 404
    assert client.post(f"/api/v1/workflows/instances/{wf['id']}/transition", headers=org_b_headers, json={"action": "approve"}).status_code == 404
    assert client.get(f"/api/v1/automation/jobs/{job['id']}", headers=org_b_headers).status_code == 404
    assert client.post(f"/api/v1/automation/jobs/{job['id']}/retry", headers=org_b_headers).status_code == 404
    assert client.post(f"/api/v1/automation/reports/{rep['id']}/run", headers=org_b_headers).status_code == 404
    assert client.get(f"/api/v1/automation/reports/runs/{run['id']}/export", headers=org_b_headers).status_code == 404

    # 2. RBAC enforcement: Read-Only Analyst cannot perform write/approval/worker mutations
    assert client.post(
        "/api/v1/monitoring/rules",
        headers=analyst_headers,
        json={"name": "Unauthorized Rule", "domain": "inventory", "metric_key": "low_stock_gap", "operator": "gt", "threshold_value": 0},
    ).status_code == 403
    assert client.post("/api/v1/monitoring/evaluate", headers=analyst_headers).status_code == 403
    assert client.put("/api/v1/notifications/preferences", headers=analyst_headers, json={"email_enabled": True}).status_code == 403
    assert client.post("/api/v1/notifications/webhooks", headers=analyst_headers, json={"name": "Bad", "url": "https://hooks.sec6.example.com/x"}).status_code == 403
    assert client.put("/api/v1/notifications/email-config", headers=analyst_headers, json={"is_enabled": True}).status_code == 403
    assert client.post("/api/v1/automation/jobs", headers=analyst_headers, json={"job_type": "evaluate_alert_rules"}).status_code == 403
    assert client.post("/api/v1/automation/jobs/process", headers=analyst_headers).status_code == 403
    assert client.post("/api/v1/automation/reports", headers=analyst_headers, json={"name": "X", "report_type": "executive_kpi", "cadence": "daily"}).status_code == 403
    assert client.post(f"/api/v1/workflows/instances/{wf['id']}/transition", headers=analyst_headers, json={"action": "approve"}).status_code == 403

    # 3. SSRF protection rejects localhost, loopback, link-local metadata, and private IP targets
    for unsafe_url in [
        "http://127.0.0.1:8000/hook",
        "http://localhost/internal",
        "http://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/webhook",
    ]:
        bad_wh = client.post(
            "/api/v1/notifications/webhooks",
            headers=org_a_headers,
            json={"name": "Unsafe", "url": unsafe_url},
        )
        assert bad_wh.status_code in (400, 422)
