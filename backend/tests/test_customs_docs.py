"""Tests for Customs Declarations and Trade Documents (PR #50)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Customs Docs Org",
            "organization_slug": "customs-docs-org",
            "admin_full_name": "Broker Lead",
            "admin_email": "broker@docs.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_customs_declarations_and_trade_documents(client: TestClient) -> None:
    headers = _auth_headers(client)

    tr = client.post(
        "/api/v1/trade/shipments",
        headers=headers,
        json={
            "direction": "import",
            "origin_country": "JP",
            "destination_country": "US",
            "incoterm": "CIF",
            "declared_value": "24000.00",
        },
    )
    assert tr.status_code == 201
    trade_id = tr.json()["id"]

    decl = client.post(
        f"/api/v1/trade/shipments/{trade_id}/declarations",
        headers=headers,
        json={
            "filing_type": "import_entry",
            "customs_authority": "Internal CBP Entry Log",
            "duty_assessed": "840.00",
            "tax_assessed": "210.00",
            "notes": "Entry summary logged internally",
        },
    )
    assert decl.status_code == 201, decl.text
    assert decl.json()["is_external_integration"] is False
    assert decl.json()["status"] == "filed"

    doc1 = client.post(
        f"/api/v1/trade/shipments/{trade_id}/documents",
        headers=headers,
        json={
            "document_type": "commercial_invoice",
            "document_number": "CI-2026-991",
            "issuer_name": "Osaka Robotics KK",
            "issue_date": "2026-12-01",
        },
    )
    assert doc1.status_code == 201
    doc1_id = doc1.json()["id"]
    assert doc1.json()["verified"] is False

    doc2 = client.post(
        f"/api/v1/trade/shipments/{trade_id}/documents",
        headers=headers,
        json={
            "document_type": "certificate_of_origin",
            "document_number": "COO-JP-772",
            "issuer_name": "Tokyo Chamber of Commerce",
        },
    )
    assert doc2.status_code == 201

    verified = client.post(f"/api/v1/trade/documents/{doc1_id}/verify", headers=headers)
    assert verified.status_code == 200
    assert verified.json()["verified"] is True

    docs_list = client.get("/api/v1/trade/documents", headers=headers, params={"trade_id": trade_id})
    assert docs_list.status_code == 200
    assert len(docs_list.json()) == 2
