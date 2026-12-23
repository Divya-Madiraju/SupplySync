"""End-to-End Phase 6 Integration Test across Monitoring, Notifications, Workflows, Workers, Reports & Metrics (PR #94)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_phase6_full_operational_automation_pipeline(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "SupplySync E2E Phase 6",
            "organization_slug": "e2e-p6-org",
            "admin_full_name": "Platform Admin",
            "admin_email": "p6e2e@example.com",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    admin_headers = {
        "Authorization": f"Bearer {reg.json()['access_token']}",
        "X-Correlation-ID": "corr-p6-e2e-pipeline",
    }

    # Add Supply Chain Manager for distinct PO approval
    roles = {
        r["name"]: r["id"]
        for r in client.get("/api/v1/organizations/roles", headers=admin_headers).json()
    }
    client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": "manager@p6e2e.example",
            "full_name": "SC Manager",
            "password": "ManagerPassword123!",
            "is_org_admin": False,
            "role_ids": [roles["Supply Chain Manager"]],
        },
    )
    mgr_headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'manager@p6e2e.example', 'password': 'ManagerPassword123!'}).json()['access_token']}",
        "X-Correlation-ID": "corr-p6-e2e-pipeline",
    }

    # 1. Seed Product, Warehouse, Low-Stock Inventory, Supplier, and Purchase Order
    prod = client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={"sku": "P6-VALVE-01", "name": "Control Valve", "unit_cost": "120.00"},
    )
    assert prod.status_code == 201

    wh = client.post(
        "/api/v1/warehouses",
        headers=admin_headers,
        json={"code": "WH-P6-1", "name": "Midwest Hub"},
    )
    assert wh.status_code == 201

    adj = client.post(
        "/api/v1/inventory/adjustments",
        headers=admin_headers,
        json={
            "warehouse_id": wh.json()["id"],
            "product_id": prod.json()["id"],
            "quantity_delta": 3,
            "movement_type": "receipt",
            "safety_stock": 20,
            "reorder_point": 25,
        },
    )
    assert adj.status_code == 200

    sup = client.post(
        "/api/v1/suppliers",
        headers=admin_headers,
        json={"code": "SUP-P6-1", "name": "Apex Hydraulics"},
    )
    assert sup.status_code == 201

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=admin_headers,
        json={
            "po_number": "PO-P6-E2E-1",
            "supplier_id": sup.json()["id"],
            "order_date": "2026-12-22",
            "items": [
                {
                    "product_id": prod.json()["id"],
                    "sku_snapshot": "P6-VALVE-01",
                    "description": "Replenishment valves",
                    "quantity_ordered": 50,
                    "unit_price": "120.00",
                }
            ],
        },
    )
    assert po.status_code == 201
    po_id = po.json()["id"]

    # 2. Configure AlertRule + Enqueue worker evaluation job -> Process tick
    rule = client.post(
        "/api/v1/monitoring/rules",
        headers=admin_headers,
        json={
            "name": "Safety Stock Breach Monitor",
            "domain": "inventory",
            "metric_key": "low_stock_gap",
            "operator": "gt",
            "threshold_value": 0,
            "severity": "critical",
            "channels": ["in_app"],
        },
    )
    assert rule.status_code == 201

    enq = client.post(
        "/api/v1/automation/jobs",
        headers=admin_headers,
        json={
            "job_type": "evaluate_alert_rules",
            "payload": {"domain": "inventory", "dispatch_notifications": True},
            "idempotency_key": "p6-e2e-inv-eval",
        },
    )
    assert enq.status_code == 201

    tick = client.post("/api/v1/automation/jobs/process", headers=admin_headers)
    assert tick.status_code == 200
    assert tick.json()["completed_count"] == 1

    # Verify alert event + inbox notification + unread count
    inbox = client.get("/api/v1/notifications?unread_only=true", headers=admin_headers)
    assert inbox.status_code == 200
    assert len(inbox.json()) >= 1
    notif_id = inbox.json()[0]["id"]
    assert client.post(f"/api/v1/notifications/{notif_id}/read", headers=admin_headers).status_code == 200

    # 3. Route PO through workflow approval
    assert (
        client.post(f"/api/v1/workflows/purchase-orders/{po_id}/submit", headers=admin_headers).json()[
            "current_state"
        ]
        == "pending_level_1"
    )
    assert (
        client.post(
            f"/api/v1/workflows/purchase-orders/{po_id}/approve",
            headers=mgr_headers,
            json={"comment": "Expedite low-stock replenishment"},
        ).json()["current_state"]
        == "approved"
    )
    assert client.get(f"/api/v1/procurement/purchase-orders/{po_id}", headers=admin_headers).json()["status"] == "approved"

    # 4. Run scheduled inventory_health report & download CSV
    rep = client.post(
        "/api/v1/automation/reports",
        headers=admin_headers,
        json={"name": "Inventory Health Snapshot", "report_type": "inventory_health", "cadence": "daily"},
    )
    assert rep.status_code == 201
    run = client.post(f"/api/v1/automation/reports/{rep.json()['id']}/run", headers=admin_headers)
    assert run.status_code == 200
    csv_export = client.get(f"/api/v1/automation/reports/runs/{run.json()['id']}/export", headers=admin_headers)
    assert csv_export.status_code == 200
    assert "WH-P6-1" in csv_export.text

    # 5. Verify observability & Prometheus metrics capture entire pipeline
    obs = client.get("/api/v1/automation/observability", headers=admin_headers).json()
    assert obs["alert_rules_active"] == 1
    assert obs["alert_events_24h"] >= 1
    assert obs["jobs_by_status"]["completed"] == 1
    assert obs["recent_report_runs_completed"] == 1
    assert "corr-p6-e2e-pipeline" in obs["recent_correlation_ids"]

    metrics = client.get("/api/v1/metrics", headers=admin_headers)
    assert metrics.status_code == 200
    assert "supplysync_alert_events_24h_total" in metrics.text
