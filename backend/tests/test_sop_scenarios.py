"""Tests for S&OP Disruption Scenario Simulator, Reproducibility & Isolation (PR #98)."""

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


def test_sop_scenario_execution_reproducibility_comparison_and_rbac(client: TestClient) -> None:
    h1 = _register(client, "sop-alpha", "sopa@example.com")
    h2 = _register(client, "sop-beta", "sopb@example.com")

    # Seed Warehouse + Product + Inventory + DemandForecast
    wh = client.post("/api/v1/warehouses", headers=h1, json={"code": "WH-SOP", "name": "SOP Hub", "total_capacity_units": 5000}).json()
    prod = client.post("/api/v1/products", headers=h1, json={"sku": "SOP-PUMP-1", "name": "Pump", "unit_cost": "100.00"}).json()
    client.post(
        "/api/v1/inventory/adjustments",
        headers=h1,
        json={"warehouse_id": wh["id"], "product_id": prod["id"], "quantity_delta": 120, "movement_type": "receipt", "safety_stock": 40, "reorder_point": 60},
    )

    # 1. Mild demand surge vs severe disruption scenario
    mild = client.post(
        "/api/v1/sop/scenarios",
        headers=h1,
        json={
            "name": "Q1 Moderate Demand Surge",
            "scenario_type": "demand_increase",
            "horizon_days": 30,
            "demand_delta_pct": 15.0,
            "auto_execute": True,
        },
    )
    assert mild.status_code == 201
    mild_data = mild.json()
    assert mild_data["status"] == "executed"
    r_mild = mild_data["latest_result"]
    assert "not guaranteed forecasts" in r_mild["methodology_note"]
    assert len(r_mild["sku_impacts"]) == 1

    # Re-executing produces identical deterministic projection
    re_run = client.post(f"/api/v1/sop/scenarios/{mild_data['id']}/execute", headers=h1).json()
    assert re_run["latest_result"]["projected_total_demand"] == r_mild["projected_total_demand"]
    assert re_run["latest_result"]["estimated_mitigation_cost"] == r_mild["estimated_mitigation_cost"]

    severe = client.post(
        "/api/v1/sop/scenarios",
        headers=h1,
        json={
            "name": "Port Strike + Supplier Capacity Drop",
            "scenario_type": "supplier_lead_time_disruption",
            "horizon_days": 30,
            "demand_delta_pct": 35.0,
            "lead_time_delta_days": 14,
            "supplier_capacity_pct": 40.0,
            "inventory_shock_pct": -20.0,
            "safety_stock_multiplier": 1.5,
            "procurement_cost_delta_pct": 10.0,
            "auto_execute": True,
        },
    )
    assert severe.status_code == 201
    r_severe = severe.json()["latest_result"]
    assert r_severe["projected_inventory_runway_days"] < r_mild["projected_inventory_runway_days"]
    assert r_severe["recommended_procurement_units"] > r_mild["recommended_procurement_units"]
    assert r_severe["supplier_disruption_impact_score"] > r_mild["supplier_disruption_impact_score"]

    # Compare both scenarios
    cmp = client.get(f"/api/v1/sop/scenarios/compare?ids={mild_data['id']},{severe.json()['id']}", headers=h1)
    assert cmp.status_code == 200
    assert len(cmp.json()["scenarios"]) == 2

    # Tenant isolation & RBAC
    assert client.get(f"/api/v1/sop/scenarios/{mild_data['id']}", headers=h2).status_code == 404
    roles = {r["name"]: r["id"] for r in client.get("/api/v1/organizations/roles", headers=h1).json()}
    client.post(
        "/api/v1/organizations/users",
        headers=h1,
        json={"email": "analyst-sop@example.com", "full_name": "Analyst", "password": "Password123!", "is_org_admin": False, "role_ids": [roles["Read-Only Analyst"]]},
    )
    ah = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'analyst-sop@example.com', 'password': 'Password123!'}).json()['access_token']}"}
    assert client.get("/api/v1/sop/scenarios", headers=ah).status_code == 200
    assert client.delete(f"/api/v1/sop/scenarios/{mild_data['id']}", headers=ah).status_code == 403
    assert client.delete(f"/api/v1/sop/scenarios/{mild_data['id']}", headers=h1).status_code == 204
