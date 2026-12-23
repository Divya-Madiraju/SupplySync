"""Phase 5 End-to-End Integration & ML Validation Workflow Verification (PR #75)."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Phase5 E2E Corp",
            "organization_slug": "phase5-e2e-corp",
            "admin_full_name": "Chief Data Officer",
            "admin_email": "cdo@p5e2e.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_phase5_end_to_end_bi_and_ai_ml_pipeline(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-P5E2E", "name": "Nordic Turbines"},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-P5E2E", "name": "Gothenburg Hub", "region": "Europe"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-P5E2E", "name": "Stator Ring", "lead_time_days": 6, "unit_cost": "120.00"},
    ).json()

    # Stock receipt + outbound usage
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh["id"],
            "product_id": prod["id"],
            "quantity_delta": 300,
            "movement_type": "receipt",
            "reorder_point": 80,
            "unit_cost": "120.00",
        },
    )
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh["id"],
            "product_id": prod["id"],
            "quantity_delta": -90,
            "movement_type": "dispatch",
        },
    )

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-P5E2E-1",
            "supplier_id": sup["id"],
            "order_date": date.today().isoformat(),
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-P5E2E",
                    "description": "Stator Ring",
                    "quantity_ordered": 50,
                    "unit_price": "120.00",
                }
            ],
        },
    ).json()

    ship = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "purchase_order_id": po["id"],
            "origin_name": "Gothenburg",
            "destination_name": "Rotterdam",
            "carrier_name": "Baltic Sea Freight",
            "total_weight_kg": 3200.0,
        },
    ).json()

    # 1. BI Overview, CSV Export & Snapshot
    ov = client.get("/api/v1/analytics/overview", headers=headers)
    assert ov.status_code == 200
    assert ov.json()["total_suppliers"] == 1
    assert client.get("/api/v1/analytics/export", headers=headers).status_code == 200
    assert (
        client.post(
            "/api/v1/analytics/snapshots",
            headers=headers,
            json={"snapshot_name": "E2E Baseline"},
        ).status_code
        == 201
    )

    # 2. BI Suppliers, Procurement & Inventory
    assert client.get("/api/v1/analytics/suppliers", headers=headers).status_code == 200
    assert client.get("/api/v1/analytics/procurement", headers=headers).status_code == 200
    assert client.get("/api/v1/analytics/inventory", headers=headers).status_code == 200

    # 3. ML Demand Forecasting + Evaluation Metrics
    fc = client.post(
        "/api/v1/intelligence/demand-forecast",
        headers=headers,
        json={"product_id": prod["id"], "warehouse_id": wh["id"], "granularity": "weekly", "horizon_periods": 6},
    )
    assert fc.status_code == 201
    assert fc.json()["mae"] >= 0.0
    assert fc.json()["rmse"] >= 0.0

    # 4. ML Delay Prediction + Validation AUC
    dp = client.post(f"/api/v1/intelligence/delay-prediction/shipment/{ship['id']}", headers=headers)
    assert dp.status_code == 201
    assert 0.0 <= dp.json()["delay_probability"] <= 1.0
    assert dp.json()["model_roc_auc"] >= 0.5

    # 5. Supplier Risk, Inventory Optimization, Procurement Intelligence, Anomaly Scan & Sustainability
    assert client.post("/api/v1/intelligence/supplier-risk", headers=headers, json={}).status_code == 201
    assert client.get("/api/v1/intelligence/supply-chain-risk", headers=headers).status_code == 200
    assert client.get("/api/v1/intelligence/inventory-optimization", headers=headers).status_code == 200
    assert client.get("/api/v1/intelligence/procurement", headers=headers).status_code == 200
    assert client.post("/api/v1/intelligence/anomalies/scan", headers=headers).status_code == 200
    sus = client.post(
        "/api/v1/intelligence/sustainability",
        headers=headers,
        json={"report_name": "E2E Footprint"},
    )
    assert sus.status_code == 201
    assert "DEFRA/EPA" in sus.json()["methodology_disclosure"]
