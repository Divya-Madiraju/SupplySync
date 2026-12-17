"""Tests for Shipment Tracking Events, Simulated GPS flagging, and Delay Detection (PR #10)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Track Org",
            "organization_slug": "track-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@track.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_tracking_events_simulated_gps_and_delay_detection(client: TestClient) -> None:
    headers = _auth_headers(client)
    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "origin_name": "Port of Newark",
            "origin_lat": 40.684,
            "origin_lng": -74.152,
            "destination_name": "Chicago Rail Yard",
            "destination_lat": 41.878,
            "destination_lng": -87.629,
            "expected_delivery_at": "2026-12-20T12:00:00Z",
        },
    ).json()

    # Manual dispatch event
    ev1 = client.post(
        f"/api/v1/shipments/{shp['id']}/tracking-events",
        headers=headers,
        json={
            "event_type": "dispatched",
            "location_name": "Newark Gate 4",
            "source": "manual",
        },
    )
    assert ev1.status_code == 201
    assert ev1.json()["is_simulated"] is False

    # Simulated GPS checkpoint with delay
    ev2 = client.post(
        f"/api/v1/shipments/{shp['id']}/simulate-gps",
        headers=headers,
        json={"progress_pct": 50.0, "delay_minutes": 180},
    )
    assert ev2.status_code == 201
    assert ev2.json()["is_simulated"] is True
    assert ev2.json()["source"] == "simulated_gps"

    summary = client.get(f"/api/v1/shipments/{shp['id']}/tracking", headers=headers).json()
    assert summary["is_delayed"] is True
    assert summary["total_delay_minutes"] == 180
    assert summary["contains_simulated_gps"] is True
    assert len(summary["events"]) == 2

    delayed = client.get("/api/v1/shipments/delayed", headers=headers).json()
    assert len(delayed) == 1
    assert delayed[0]["id"] == shp["id"]
