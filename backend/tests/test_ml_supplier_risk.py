"""Tests for Explainable Supplier & Supply Chain Risk Intelligence (PR #68)."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Risk Intel Org",
            "organization_slug": "risk-intel-org",
            "admin_full_name": "Risk Lead",
            "admin_email": "risk@intel.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_supplier_risk_scoring_concentration_and_vulnerability_summary(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-RSK-1", "name": "Single Source Foundry", "risk_level": "high"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-RSK-1", "name": "Precision Casting"},
    ).json()

    po_res = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-RSK-1",
            "supplier_id": sup["id"],
            "order_date": date.today().isoformat(),
            "items": [
                {
                    "product_id": prod["id"],
                    "sku_snapshot": "SKU-RSK-1",
                    "description": "Precision Casting",
                    "quantity_ordered": 100,
                    "unit_price": "250.00",
                }
            ],
        },
    )
    assert po_res.status_code == 201, po_res.text
    po = po_res.json()

    ship = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "purchase_order_id": po["id"],
            "origin_name": "Foundry Port",
            "destination_name": "Plant A",
            "carrier_name": "OceanLine",
        },
    ).json()
    client.post(
        f"/api/v1/shipments/{ship['id']}/tracking-events",
        headers=headers,
        json={"event_type": "delay_reported", "location_name": "Port Hold", "delay_minutes": 360},
    )

    client.post(
        "/api/v1/compliance/violations",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "severity": "critical",
            "description": "Expired safety certification",
        },
    )

    eval_res = client.post("/api/v1/intelligence/supplier-risk", headers=headers, json={})
    assert eval_res.status_code == 201
    rows = eval_res.json()
    assert len(rows) == 1
    assert rows[0]["overall_risk_score"] >= 50.0
    assert rows[0]["risk_tier"] in {"medium", "high", "critical"}
    assert len(rows[0]["dimensions"]) == 5
    assert len(rows[0]["mitigations"]) >= 1

    vuln_res = client.get("/api/v1/intelligence/supply-chain-risk", headers=headers)
    assert vuln_res.status_code == 200
    vuln = vuln_res.json()
    assert vuln["overall_network_risk_score"] == rows[0]["overall_risk_score"]
    assert any("Single Source Foundry" in msg for msg in vuln["single_source_dependency_alerts"])

    hist_res = client.get("/api/v1/intelligence/supplier-risk", headers=headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 1
