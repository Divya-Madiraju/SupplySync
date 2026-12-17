"""Integration tests for Supplier Management lifecycle, contracts, performance scoring, and comparison."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, slug: str, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Org {slug}",
            "organization_slug": slug,
            "admin_full_name": "Admin",
            "admin_email": email,
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_supplier_onboarding_contracts_performance_and_comparison(client: TestClient) -> None:
    headers = _auth_headers(client, "sup-org", "admin@sup.com")
    headers_other = _auth_headers(client, "sup-other", "other@sup.com")

    s1 = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={
            "code": "sup-001",
            "name": "Apex Precision Components",
            "category": "Electronics",
            "tier": "strategic",
            "country": "Germany",
            "city": "Munich",
            "payment_terms": "NET_45",
            "currency": "EUR",
            "risk_level": "low",
        },
    )
    assert s1.status_code == 201
    s1_id = s1.json()["id"]
    assert s1.json()["code"] == "SUP-001"

    # Verify onboarding
    verify = client.post(f"/api/v1/suppliers/{s1_id}/verify", headers=headers)
    assert verify.status_code == 200
    assert verify.json()["onboarding_status"] == "approved"
    assert verify.json()["verification_status"] == "verified"

    # Add contact & contract
    contact = client.post(
        f"/api/v1/suppliers/{s1_id}/contacts",
        headers=headers,
        json={
            "full_name": "Hannah Weber",
            "role_title": "Key Account Director",
            "email": "hannah@apex.de",
            "is_primary": True,
        },
    )
    assert contact.status_code == 201

    contract = client.post(
        f"/api/v1/suppliers/{s1_id}/contracts",
        headers=headers,
        json={
            "contract_number": "MSA-2026-01",
            "title": "Annual Precision Supply Agreement",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "contract_value": "450000.00",
            "currency": "EUR",
            "sla_on_time_target_pct": "96.50",
        },
    )
    assert contract.status_code == 201

    # Record performance evaluation -> composite score calculated automatically
    perf = client.post(
        f"/api/v1/suppliers/{s1_id}/performance",
        headers=headers,
        json={
            "evaluation_period": "2026-Q4",
            "on_time_delivery_pct": "96.00",
            "defect_rate_pct": "1.00",
            "fulfillment_rate_pct": "98.00",
            "avg_delay_days": "0.50",
            "responsiveness_score": "92.00",
            "cost_competitiveness_score": "88.00",
        },
    )
    assert perf.status_code == 201
    # 96*0.35 + 98*0.25 + (100-5)*0.20 + 92*0.10 + 88*0.10 = 33.6 + 24.5 + 19.0 + 9.2 + 8.8 = 95.10
    assert perf.json()["composite_score"] == "95.10"

    detail = client.get(f"/api/v1/suppliers/{s1_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["overall_rating"] == "95.10"
    assert len(detail.json()["contacts"]) == 1
    assert len(detail.json()["contracts"]) == 1

    # Compare endpoint
    comp = client.get(f"/api/v1/suppliers/compare?ids={s1_id}", headers=headers)
    assert comp.status_code == 200
    assert comp.json()[0]["active_contracts"] == 1

    # Tenant isolation check
    assert client.get(f"/api/v1/suppliers/{s1_id}", headers=headers_other).status_code == 404
