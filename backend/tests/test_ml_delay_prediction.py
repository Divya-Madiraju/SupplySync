"""Tests for Shipment Delay Prediction ML Classifier & Explainability (PR #67)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Delay ML Org",
            "organization_slug": "delay-ml-org",
            "admin_full_name": "Logistics Scientist",
            "admin_email": "delay@ml.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_shipment_delay_prediction_evaluation_and_factor_explainability(client: TestClient) -> None:
    headers = _auth_headers(client)

    ship = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "origin_name": "Shanghai Port",
            "destination_name": "Los Angeles DC",
            "carrier_name": "Pacific Freight",
            "priority": "urgent",
            "total_weight_kg": 4500.0,
        },
    ).json()

    # Report a delay event to test real shipment status & delay signal pickup
    client.post(
        f"/api/v1/shipments/{ship['id']}/tracking-events",
        headers=headers,
        json={
            "event_type": "delay_reported",
            "location_name": "Customs Inspection Terminal",
            "delay_minutes": 480,
            "notes": "Customs hold inspection",
        },
    )

    res = client.post(
        f"/api/v1/intelligence/delay-prediction/shipment/{ship['id']}",
        headers=headers,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["shipment_id"] == ship["id"]
    assert 0.0 <= body["delay_probability"] <= 1.0
    assert body["delay_probability"] >= 0.55
    assert body["risk_tier"] in {"high", "critical"}
    assert body["model_accuracy"] >= 0.5
    assert body["model_roc_auc"] >= 0.5
    assert body["uses_synthetic_training"] is True
    assert len(body["contributing_factors"]) == 5

    # Ad-hoc low-risk prediction request
    low_res = client.post(
        "/api/v1/intelligence/delay-prediction",
        headers=headers,
        json={
            "carrier_name": "FastExpress",
            "origin_name": "Newark",
            "destination_name": "Philadelphia",
            "distance_km": 140.0,
            "weight_kg": 320.0,
            "priority": "low",
            "carrier_historical_delay_rate": 0.03,
            "exception_count": 0,
        },
    )
    assert low_res.status_code == 201
    assert low_res.json()["delay_probability"] < body["delay_probability"]

    list_res = client.get("/api/v1/intelligence/delay-prediction", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 2
