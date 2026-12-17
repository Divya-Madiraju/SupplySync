"""Tests for Supplier Certifications and Regulatory Document Expiry Tracking (PR #40)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Cert Org",
            "organization_slug": "cert-org",
            "admin_full_name": "Compliance Mgr",
            "admin_email": "cm@cert.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_certifications_expiry_alerts_and_regulatory_docs(client: TestClient) -> None:
    headers = _auth_headers(client)

    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-CERT", "name": "BioPharma Supplies"},
    ).json()

    issued = (date.today() - timedelta(days=340)).isoformat()
    exp_soon = (date.today() + timedelta(days=20)).isoformat()

    cert = client.post(
        "/api/v1/compliance/certifications",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "certification_name": "ISO 13485 Medical QMS",
            "issuing_body": "BSI Assurance",
            "certificate_number": "MD-774190",
            "issued_date": issued,
            "expiry_date": exp_soon,
        },
    )
    assert cert.status_code == 201, cert.text

    alerts = client.get("/api/v1/compliance/certifications/expiring?within_days=30", headers=headers)
    assert alerts.status_code == 200
    assert len(alerts.json()) == 1
    assert alerts.json()[0]["certificate_number"] == "MD-774190"

    doc = client.post(
        "/api/v1/compliance/documents",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "document_type": "rohs_declaration",
            "jurisdiction": "EU",
            "title": "RoHS Compliance Attestation",
            "file_name": "rohs-2026.pdf",
        },
    )
    assert doc.status_code == 201, doc.text
