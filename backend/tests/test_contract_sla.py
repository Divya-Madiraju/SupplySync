"""Tests for Contract SLA Monitoring, Breach Detection, and Performance Summary (PR #33)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "SLA Org",
            "organization_slug": "sla-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@sla.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_contract_sla_definition_breach_and_performance(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-SLA", "name": "Titan Logistics Partner"},
    ).json()
    contract = client.post(
        "/api/v1/contracts",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "contract_number": "SLA-2026-01",
            "title": "Annual SLA Agreement",
            "category": "sla_agreement",
            "start_date": "2026-01-01",
            "end_date": "2027-01-01",
            "contract_value": "100000.00",
        },
    ).json()
    cid = contract["id"]

    sla_otd = client.post(
        f"/api/v1/contracts/{cid}/slas",
        headers=headers,
        json={
            "metric_name": "On-Time Delivery",
            "metric_type": "on_time_delivery",
            "target_value": "95.00",
            "comparator": "gte",
            "unit": "pct",
        },
    )
    assert sla_otd.status_code == 201
    sla_id = sla_otd.json()["id"]

    # Compliant observation
    m1 = client.post(
        f"/api/v1/contracts/{cid}/sla-metrics",
        headers=headers,
        json={"sla_id": sla_id, "measurement_period": "2026-Q1", "observed_value": "97.50"},
    )
    assert m1.status_code == 201
    assert m1.json()["is_breach"] is False

    # Breached observation escalates risk_level -> high
    m2 = client.post(
        f"/api/v1/contracts/{cid}/sla-metrics",
        headers=headers,
        json={"sla_id": sla_id, "measurement_period": "2026-Q2", "observed_value": "88.00"},
    )
    assert m2.status_code == 201
    assert m2.json()["is_breach"] is True

    perf = client.get(f"/api/v1/contracts/{cid}/performance", headers=headers)
    assert perf.status_code == 200
    body = perf.json()
    assert body["total_slas"] == 1
    assert body["total_measurements"] == 2
    assert body["breach_count"] == 1
    assert body["compliance_rate_pct"] == 50.0
    assert body["risk_level"] == "high"
