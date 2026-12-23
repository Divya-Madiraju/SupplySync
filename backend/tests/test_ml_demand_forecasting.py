"""Tests for ML Demand Forecasting Engine (PR #66)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Forecast ML Org",
            "organization_slug": "forecast-ml-org",
            "admin_full_name": "ML Engineer",
            "admin_email": "ml@forecast.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_demand_forecast_generation_evaluation_and_persistence(client: TestClient) -> None:
    headers = _auth_headers(client)

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-ML-01", "name": "Controller Board"},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-ML-1", "name": "Midwest DC", "region": "Midwest"},
    ).json()

    # Seed sparse outbound movement history
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh["id"],
            "product_id": prod["id"],
            "quantity_delta": 200,
            "movement_type": "receipt",
            "unit_cost": "18.00",
        },
    )
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "warehouse_id": wh["id"],
            "product_id": prod["id"],
            "quantity_delta": -45,
            "movement_type": "dispatch",
        },
    )

    # Run GradientBoosting weekly forecast
    res = client.post(
        "/api/v1/intelligence/demand-forecast",
        headers=headers,
        json={
            "product_id": prod["id"],
            "warehouse_id": wh["id"],
            "granularity": "weekly",
            "horizon_periods": 6,
            "algorithm": "gradient_boosting_regressor",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["uses_synthetic_baseline"] is True
    assert "synthetic" in body["baseline_disclosure"].lower()
    assert body["mae"] >= 0.0
    assert body["rmse"] >= 0.0
    assert body["trend_direction"] in {"increasing", "decreasing", "stable"}
    assert sum(1 for p in body["forecast_points"] if not p["is_historical"]) == 6
    assert "lag_1" in body["feature_importance"]

    # Run Ridge monthly forecast & verify list endpoint returns both
    ridge_res = client.post(
        "/api/v1/intelligence/demand-forecast",
        headers=headers,
        json={
            "region": "Midwest",
            "granularity": "monthly",
            "horizon_periods": 4,
            "algorithm": "ridge_regression",
        },
    )
    assert ridge_res.status_code == 201

    list_res = client.get("/api/v1/intelligence/demand-forecast", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 2
