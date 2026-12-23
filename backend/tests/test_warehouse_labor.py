"""Tests for Warehouse Labor, Shift Scheduling, Task Integration & Productivity (PR #99)."""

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


def test_warehouse_labor_shift_task_assignment_and_productivity(client: TestClient) -> None:
    h1 = _register(client, "labor-alpha", "labora@example.com")
    h2 = _register(client, "labor-beta", "laborb@example.com")

    wh1 = client.post("/api/v1/warehouses", headers=h1, json={"code": "WH-LAB-1", "name": "North FC"}).json()
    wh2 = client.post("/api/v1/warehouses", headers=h1, json={"code": "WH-LAB-2", "name": "South FC"}).json()

    # Register worker & shift at WH-1
    worker = client.post(
        "/api/v1/warehouse-labor/workers",
        headers=h1,
        json={"warehouse_id": wh1["id"], "worker_code": "W-101", "full_name": "Jordan Patel", "role_specialty": "picker"},
    )
    assert worker.status_code == 201
    w_id = worker.json()["id"]

    shift = client.post(
        "/api/v1/warehouse-labor/shifts",
        headers=h1,
        json={
            "warehouse_id": wh1["id"],
            "shift_name": "Morning Pick Wave",
            "shift_date": "2026-12-23",
            "start_hour": 6,
            "end_hour": 14,
            "planned_headcount": 4,
            "sla_target_minutes": 40,
        },
    )
    assert shift.status_code == 201
    s_id = shift.json()["id"]

    # Create shift at WH-2 to verify cross-warehouse constraint check
    shift_wh2 = client.post(
        "/api/v1/warehouse-labor/shifts",
        headers=h1,
        json={"warehouse_id": wh2["id"], "shift_name": "South Wave", "shift_date": "2026-12-23"},
    ).json()
    assert (
        client.post(
            "/api/v1/warehouse-labor/assignments",
            headers=h1,
            json={"shift_id": shift_wh2["id"], "worker_id": w_id, "task_type": "picking"},
        ).status_code
        == 422
    )

    # Create existing WMS task & assign worker
    task = client.post(
        f"/api/v1/warehouses/{wh1['id']}/tasks",
        headers=h1,
        json={"task_type": "picking", "reference_code": "PICK-881", "priority": "high"},
    ).json()

    assign = client.post(
        "/api/v1/warehouse-labor/assignments",
        headers=h1,
        json={"shift_id": s_id, "worker_id": w_id, "warehouse_task_id": task["id"], "task_type": "picking"},
    )
    assert assign.status_code == 201
    a_id = assign.json()["id"]

    # Verify linked WarehouseTask transitioned to in_progress
    tasks_mid = client.get(f"/api/v1/warehouses/{wh1['id']}/tasks", headers=h1).json()
    assert tasks_mid[0]["status"] == "in_progress"

    # Complete assignment -> task becomes completed & productivity record recorded
    comp = client.post(
        f"/api/v1/warehouse-labor/assignments/{a_id}/complete",
        headers=h1,
        json={"units_processed": 100, "error_units": 2, "completion_minutes": 30},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    tasks_done = client.get(f"/api/v1/warehouses/{wh1['id']}/tasks", headers=h1).json()
    assert tasks_done[0]["status"] == "completed"

    # Analytics reflect throughput & accuracy cleanly with honest methodology note
    analytics = client.get(f"/api/v1/warehouse-labor/analytics?warehouse_id={wh1['id']}", headers=h1).json()
    assert analytics["tasks_completed"] == 1
    assert analytics["pick_accuracy_pct"] == 98.0
    assert analytics["sla_compliance_pct"] == 100.0
    assert "staffing capacity planning" in analytics["methodology_note"]

    # Tenant isolation & RBAC
    assert len(client.get("/api/v1/warehouse-labor/workers", headers=h2).json()) == 0
    assert (
        client.post(
            f"/api/v1/warehouse-labor/assignments/{a_id}/complete",
            headers=h2,
            json={"units_processed": 10, "completion_minutes": 10},
        ).status_code
        == 404
    )

    roles = {r["name"]: r["id"] for r in client.get("/api/v1/organizations/roles", headers=h1).json()}
    client.post(
        "/api/v1/organizations/users",
        headers=h1,
        json={"email": "analyst-lab@example.com", "full_name": "Analyst", "password": "Password123!", "is_org_admin": False, "role_ids": [roles["Read-Only Analyst"]]},
    )
    ah = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'analyst-lab@example.com', 'password': 'Password123!'}).json()['access_token']}"}
    assert client.get("/api/v1/warehouse-labor/analytics", headers=ah).status_code == 200
    assert (
        client.post(
            "/api/v1/warehouse-labor/workers",
            headers=ah,
            json={"warehouse_id": wh1["id"], "worker_code": "W-FORBID", "full_name": "Blocked"},
        ).status_code
        == 403
    )
