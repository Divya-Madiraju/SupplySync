"""Tests for Driver Management, Compliance Expiry Alerts, and RBAC PII Masking (PR #14)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def test_driver_compliance_and_pii_redaction(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Driver Org",
            "organization_slug": "driver-org",
            "admin_full_name": "Admin",
            "admin_email": "admin@drv.com",
            "admin_password": "Password123!",
        },
    ).json()
    admin_headers = {"Authorization": f"Bearer {reg['access_token']}"}

    # Register driver with license expiring in 10 days
    soon = (date.today() + timedelta(days=10)).isoformat()
    drv = client.post(
        "/api/v1/fleet/drivers",
        headers=admin_headers,
        json={
            "employee_code": "DRV-101",
            "full_name": "Marcus Vance",
            "phone": "+1-555-867-5309",
            "email": "marcus@drv.com",
            "license_number": "CDL99887766",
            "license_class": "CDL-A",
            "license_expiry_date": soon,
        },
    )
    assert drv.status_code == 201
    assert drv.json()["pii_redacted"] is False
    assert drv.json()["license_number"] == "CDL99887766"
    drv_id = drv.json()["id"]

    # Add medical card
    doc = client.post(
        f"/api/v1/fleet/drivers/{drv_id}/documents",
        headers=admin_headers,
        json={
            "document_type": "medical_card",
            "document_number": "MED-554433",
            "expiry_date": soon,
        },
    )
    assert doc.status_code == 201

    # Compliance alerts detect upcoming expiry
    alerts = client.get("/api/v1/fleet/drivers/compliance-alerts?days_ahead=30", headers=admin_headers).json()
    assert len(alerts) == 2

    # Create Read-Only Analyst user (lacks drivers:pii_read)
    roles = {r["name"]: r["id"] for r in client.get("/api/v1/organizations/roles", headers=admin_headers).json()}
    client.post(
        "/api/v1/organizations/users",
        headers=admin_headers,
        json={
            "email": "analyst@drv.com",
            "full_name": "Analyst",
            "password": "AnalystPassword123!",
            "role_ids": [roles["Read-Only Analyst"]],
        },
    )
    analyst_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@drv.com", "password": "AnalystPassword123!"},
    ).json()["access_token"]
    analyst_headers = {"Authorization": f"Bearer {analyst_tok}"}

    masked = client.get(f"/api/v1/fleet/drivers/{drv_id}", headers=analyst_headers).json()
    assert masked["pii_redacted"] is True
    assert masked["license_number"].endswith("7766")
    assert masked["license_number"].startswith("*")
    assert masked["email"] == "***@redacted"
