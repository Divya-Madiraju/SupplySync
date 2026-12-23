"""Phase 4 End-to-End Cross-Module Enterprise Workflow Integration Test (PR #60)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Enterprise E2E Org",
            "organization_slug": "enterprise-e2e-org",
            "admin_full_name": "VP Supply Chain",
            "admin_email": "vp@enterprise.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_full_phase4_enterprise_supply_chain_lifecycle(client: TestClient) -> None:
    headers = _auth_headers(client)

    # 1. Master entities: Supplier, Product, Dual Warehouses
    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "MedTech Precision AG", "code": "SUP-E2E", "country": "Germany", "currency": "USD"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "SKU-E2E-CRYO", "name": "Biologic Vial", "is_cold_chain": True, "requires_batch_tracking": True},
    ).json()
    wh1 = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-E2E-1", "name": "Primary Cold Hub", "supports_cold_chain": True, "total_capacity_units": 5000},
    ).json()
    wh2 = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-E2E-2", "name": "Regional Depot", "total_capacity_units": 3000},
    ).json()

    # 2. Contract + Approval + Compliance Profile
    contract_res = client.post(
        "/api/v1/contracts",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "contract_number": "CTR-E2E-001",
            "title": "Cryo Supply MSA",
            "category": "master_supply",
            "start_date": "2026-01-01",
            "end_date": "2027-06-01",
            "contract_value": "100000.00",
        },
    )
    assert contract_res.status_code == 201, contract_res.text
    contract = contract_res.json()
    assert client.post(f"/api/v1/contracts/{contract['id']}/submit", headers=headers).status_code == 200
    assert client.post(f"/api/v1/contracts/{contract['id']}/approve", headers=headers).status_code == 200

    rule = client.post(
        "/api/v1/compliance/rules",
        headers=headers,
        json={
            "rule_code": "GDP-01",
            "title": "Good Distribution Practice",
            "jurisdiction": "EU-GDP",
            "category": "environmental",
            "severity": "high",
        },
    )
    assert rule.status_code == 201, rule.text
    rule = rule.json()
    prof = client.post(
        "/api/v1/compliance/profiles",
        headers=headers,
        json={"supplier_id": sup["id"]},
    ).json()
    assert client.post(
        f"/api/v1/compliance/profiles/{prof['id']}/checklists",
        headers=headers,
        json={"rule_id": rule["id"], "criterion_title": "EU GDP Cold Chain Check", "passed": True},
    ).status_code == 201

    # 3. Import Dossier + PO -> GRN -> Quality Inspection -> 3-way Finance Match & Vendor Payment
    trade = client.post(
        "/api/v1/trade/shipments",
        headers=headers,
        json={"direction": "import", "supplier_id": sup["id"], "origin_country": "DE", "destination_country": "US", "declared_value": "4000.00", "duty_rate_percent": "5.00"},
    ).json()
    assert trade["estimated_duty_amount"] == "200.00"

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-E2E-1",
            "supplier_id": sup["id"],
            "order_date": "2026-12-01",
            "items": [{"product_id": prod["id"], "sku_snapshot": "SKU-E2E-CRYO", "description": "Biologic Vial", "quantity_ordered": 40, "unit_price": "100.00"}],
        },
    ).json()
    client.post(f"/api/v1/procurement/purchase-orders/{po['id']}/approve", headers=headers)
    grn = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/receive",
        headers=headers,
        json={"grn_number": "GRN-E2E-1", "warehouse_id": wh1["id"], "items": [{"po_item_id": po["items"][0]["id"], "quantity_received": 40, "quantity_rejected": 0}]},
    ).json()
    insp = client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "product_id": prod["id"],
            "purchase_order_id": po["id"],
            "goods_receipt_id": grn["id"],
            "warehouse_id": wh1["id"],
            "inspected_quantity": 40,
            "accepted_quantity": 40,
            "rejected_quantity": 0,
        },
    )
    assert insp.status_code == 201, insp.text

    pinv = client.post(
        "/api/v1/procurement/invoices",
        headers=headers,
        json={"invoice_number": "PINV-E2E-1", "purchase_order_id": po["id"], "supplier_id": sup["id"], "invoice_date": "2026-12-02", "due_date": "2027-01-01", "amount": "4000.00"},
    ).json()
    recon = client.post(f"/api/v1/finance/reconciliations/purchase-invoice/{pinv['id']}", headers=headers).json()
    assert recon["match_status"] == "matched"

    pay = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={"supplier_id": sup["id"], "purchase_invoice_id": pinv["id"], "amount": "4000.00", "payment_method": "wire", "scheduled_date": "2026-12-20"},
    ).json()
    client.post(f"/api/v1/finance/payments/{pay['id']}/approve", headers=headers)
    assert client.post(f"/api/v1/finance/payments/{pay['id']}/execute", headers=headers).json()["status"] == "paid"

    # 4. Cold Chain Telemetry, Traceability Batch, & Distribution Network
    cc_prof = client.post(
        "/api/v1/coldchain/profiles",
        headers=headers,
        json={"product_id": prod["id"], "warehouse_id": wh1["id"], "min_temp_c": "2.00", "max_temp_c": "8.00"},
    ).json()
    assert client.post(
        "/api/v1/coldchain/readings",
        headers=headers,
        json={"profile_id": cc_prof["id"], "sensor_id": "SIM-E2E", "temperature_c": "5.00", "is_simulated": True},
    ).json()["is_excursion"] is False

    batch = client.post(
        "/api/v1/traceability/batches",
        headers=headers,
        json={"batch_number": "BAT-E2E-1", "product_id": prod["id"], "supplier_id": sup["id"], "warehouse_id": wh1["id"], "quantity_produced": 40},
    ).json()
    assert client.get(f"/api/v1/traceability/batches/{batch['id']}/lineage", headers=headers).status_code == 200

    dc1 = client.post("/api/v1/network/centers", headers=headers, json={"warehouse_id": wh1["id"], "dc_tier": "primary_hub"}).json()
    dc2 = client.post("/api/v1/network/centers", headers=headers, json={"warehouse_id": wh2["id"], "dc_tier": "regional_dc"}).json()
    plan = client.post("/api/v1/network/transfers", headers=headers, json={"source_dc_id": dc1["id"], "destination_dc_id": dc2["id"], "quantity": 20}).json()
    assert client.post(f"/api/v1/network/transfers/{plan['id']}/dispatch", headers=headers).json()["status"] == "dispatched"
