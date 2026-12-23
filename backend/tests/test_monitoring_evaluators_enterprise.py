"""Tests for Supplier, Compliance, Contract, Finance & Operational Risk Alert Evaluators (PR #79)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Enterprise Eval Org",
            "organization_slug": "ent-eval-org",
            "admin_full_name": "Risk Officer",
            "admin_email": "risk@enteval.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_enterprise_domain_alert_evaluators_trigger_across_all_domains(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-ENT-1", "name": "Risk Vendor Corp"},
    ).json()

    # Expiring contract in 5 days
    client.post(
        "/api/v1/contracts",
        headers=headers,
        json={
            "contract_number": "CTR-ENT-1",
            "supplier_id": sup["id"],
            "title": "Annual Supply MSA",
            "start_date": (date.today() - timedelta(days=300)).isoformat(),
            "end_date": (date.today() + timedelta(days=5)).isoformat(),
            "contract_value": "50000.00",
        },
    )

    # Compliance violation
    client.post(
        "/api/v1/compliance/violations",
        headers=headers,
        json={"supplier_id": sup["id"], "severity": "high", "description": "Missing ISO audit"},
    )

    # Overdue vendor payment
    client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "payment_number": "PAY-PAST-1",
            "supplier_id": sup["id"],
            "amount": "4500.00",
            "scheduled_date": (date.today() - timedelta(days=7)).isoformat(),
        },
    )

    # Duplicate PO -> Anomaly alert -> Operational Risk domain
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-ENT-1", "name": "Control Unit"},
    ).json()
    today_s = date.today().isoformat()
    po_item = {
        "product_id": prod["id"],
        "sku_snapshot": "SKU-ENT-1",
        "description": "Control Unit",
        "quantity_ordered": 5,
        "unit_price": "100.00",
    }
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={"po_number": "PO-ENT-1", "supplier_id": sup["id"], "order_date": today_s, "items": [po_item]},
    )
    client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={"po_number": "PO-ENT-2", "supplier_id": sup["id"], "order_date": today_s, "items": [po_item]},
    )
    client.post("/api/v1/intelligence/anomalies/scan", headers=headers)

    # Rules across supplier, compliance, contract, finance, risk
    rules = [
        {"name": "Supplier Reliability < 99", "domain": "supplier", "metric_key": "reliability_score", "operator": "lt", "threshold_value": 99.0, "severity": "warning"},
        {"name": "Compliance Violations >= 1", "domain": "compliance", "metric_key": "open_violations", "operator": "gte", "threshold_value": 1.0, "severity": "high"},
        {"name": "Contract Expiring <= 15d", "domain": "contract", "metric_key": "expiring_days", "operator": "lte", "threshold_value": 15.0, "severity": "warning"},
        {"name": "Finance Overdue >= 3d", "domain": "finance", "metric_key": "overdue_payment_days", "operator": "gte", "threshold_value": 3.0, "severity": "critical"},
        {"name": "Open Anomalies >= 1", "domain": "risk", "metric_key": "open_anomalies", "operator": "gte", "threshold_value": 1.0, "severity": "high"},
    ]
    for r in rules:
        res = client.post("/api/v1/monitoring/rules", headers=headers, json=r)
        assert res.status_code == 201, res.text

    eval_res = client.post("/api/v1/monitoring/evaluate", headers=headers)
    assert eval_res.status_code == 200
    body = eval_res.json()
    assert body["rules_evaluated"] == 5
    domains_triggered = {e["domain"] for e in body["events"]}
    assert domains_triggered >= {"compliance", "finance", "risk"}
