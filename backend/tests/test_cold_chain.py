"""Tests for Cold Chain Profiles, Simulated Telemetry, and Excursion Alerts (PR #58)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Cold Chain Org",
            "organization_slug": "cold-chain-org",
            "admin_full_name": "Cold Chain Engineer",
            "admin_email": "cold@coldchain.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_cold_chain_profile_excursion_detection_and_compliance_report(
    client: TestClient,
) -> None:
    headers = _auth_headers(client)

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-CLD-1", "name": "mRNA Vaccine Vial", "is_cold_chain": True},
    ).json()
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-CLD", "name": "Cryo Vault Boston", "supports_cold_chain": True},
    ).json()

    prof = client.post(
        "/api/v1/coldchain/profiles",
        headers=headers,
        json={
            "product_id": prod["id"],
            "warehouse_id": wh["id"],
            "min_temp_c": "2.00",
            "max_temp_c": "8.00",
            "target_humidity_pct": "45.00",
        },
    )
    assert prof.status_code == 201, prof.text
    prof_id = prof.json()["id"]

    # Normal reading
    ok_read = client.post(
        "/api/v1/coldchain/readings",
        headers=headers,
        json={
            "profile_id": prof_id,
            "sensor_id": "SIM-SENS-101",
            "temperature_c": "4.50",
            "is_simulated": True,
        },
    )
    assert ok_read.status_code == 201
    assert ok_read.json()["is_excursion"] is False
    assert ok_read.json()["is_simulated"] is True

    # Excursion reading (12.50C -> +4.50C critical deviation above 8.00C)
    bad_read = client.post(
        "/api/v1/coldchain/readings",
        headers=headers,
        json={
            "profile_id": prof_id,
            "sensor_id": "SIM-SENS-101",
            "temperature_c": "12.50",
            "is_simulated": True,
        },
    )
    assert bad_read.status_code == 201
    assert bad_read.json()["is_excursion"] is True

    alerts = client.get("/api/v1/coldchain/alerts", headers=headers).json()
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "critical"
    assert alerts[0]["deviation_c"] == "4.50"

    ack = client.post(
        f"/api/v1/coldchain/alerts/{alerts[0]['id']}/acknowledge", headers=headers
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    report = client.get("/api/v1/coldchain/compliance-report", headers=headers).json()
    assert report["total_readings"] == 2
    assert report["simulated_readings_count"] == 2
    assert report["excursion_count"] == 1
    assert report["compliance_rate_percent"] == "50.00"
    assert "simulated" in report["telemetry_disclosure"].lower()
