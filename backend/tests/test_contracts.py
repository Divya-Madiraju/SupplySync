"""Tests for Contract Lifecycle Management Foundation (PR #31)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Contract Org",
            "organization_slug": "contract-org",
            "admin_full_name": "Legal Lead",
            "admin_email": "legal@contract.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_contract_registration_versioning_documents_and_audit(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-CON", "name": "Precision Components Ltd"},
    )
    assert sup.status_code == 201
    supplier_id = sup.json()["id"]

    res = client.post(
        "/api/v1/contracts",
        headers=headers,
        json={
            "supplier_id": supplier_id,
            "contract_number": "MSA-2026-01",
            "title": "2026 Master Supply Agreement",
            "category": "master_supply",
            "start_date": "2026-01-01",
            "end_date": "2027-01-01",
            "contract_value": "650000.00",
            "sla_on_time_target_pct": "97.50",
            "terms_summary": "Net 30 delivery with quarterly price lock",
        },
    )
    assert res.status_code == 201, res.text
    contract = res.json()
    contract_id = contract["id"]
    assert contract["version_number"] == 1
    assert contract["risk_level"] == "medium"
    assert len(contract["versions"]) == 1

    # Add amended contract version v2
    ver = client.post(
        f"/api/v1/contracts/{contract_id}/versions",
        headers=headers,
        json={
            "change_summary": "Added cold-chain packaging addendum",
            "terms_text": "Net 30 delivery + validated insulated pallets",
        },
    )
    assert ver.status_code == 201, ver.text
    assert ver.json()["version_number"] == 2

    # Attach signed PDF document metadata
    doc = client.post(
        f"/api/v1/contracts/{contract_id}/documents",
        headers=headers,
        json={
            "document_type": "msa",
            "title": "Executed MSA PDF",
            "file_name": "MSA-2026-01-signed.pdf",
            "file_url": "/storage/contracts/MSA-2026-01-signed.pdf",
        },
    )
    assert doc.status_code == 201, doc.text

    detail = client.get(f"/api/v1/contracts/{contract_id}", headers=headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["version_number"] == 2
    assert len(body["versions"]) == 2
    assert len(body["documents"]) == 1
    assert len(body["audit_events"]) == 3
