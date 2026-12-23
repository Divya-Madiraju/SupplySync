"""Tests for Email-Ready Notification Delivery, Honest Unconfigured Reporting & Retries (PR #82)."""

from __future__ import annotations

from email.message import EmailMessage

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.notifications import EmailDeliveryConfig
from app.services.email_delivery_service import dispatch_pending_emails


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Email Notif Org",
            "organization_slug": "email-notif-org",
            "admin_full_name": "Mail Admin",
            "admin_email": "mail@example.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_email_delivery_honest_unconfigured_smtp_success_and_retry(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)

    # Enable email preference with destination address
    client.put(
        "/api/v1/notifications/preferences",
        headers=headers,
        json={"in_app_enabled": True, "email_enabled": True, "email_address": "ops@supplysync.example"},
    )

    n1 = client.post(
        "/api/v1/notifications",
        headers=headers,
        json={"domain": "finance", "severity": "high", "title": "Overdue Pay", "message": "PAY-1 due", "channels": ["email"]},
    )
    assert n1.status_code == 201
    org_id = n1.json()["organization_id"]

    # Without SMTP host enabled, dispatch honestly marks skipped_unconfigured (never delivered)
    unconf = client.post("/api/v1/notifications/email/dispatch", headers=headers)
    assert unconf.status_code == 200
    assert unconf.json()["skipped_unconfigured_count"] == 1
    assert unconf.json()["delivered_count"] == 0
    attempt_id = unconf.json()["attempts"][0]["id"]

    # Configure SMTP host & retry attempt
    cfg_res = client.put(
        "/api/v1/notifications/email-config",
        headers=headers,
        json={
            "smtp_host": "smtp.internal.example",
            "smtp_port": 587,
            "from_address": "noreply@supplysync.example",
            "is_enabled": True,
        },
    )
    assert cfg_res.status_code == 200
    assert cfg_res.json()["is_enabled"] is True

    retry_res = client.post(f"/api/v1/notifications/deliveries/{attempt_id}/retry", headers=headers)
    assert retry_res.status_code == 200
    assert retry_res.json()["status"] == "retrying"

    # Simulate real SMTP acceptance via injected sender callback
    sent_messages: list[EmailMessage] = []

    def _fake_smtp(_cfg: EmailDeliveryConfig, msg: EmailMessage) -> None:
        sent_messages.append(msg)

    res_ok = dispatch_pending_emails(db_session, organization_id=org_id, smtp_sender=_fake_smtp)
    assert res_ok.delivered_count == 1
    assert len(sent_messages) == 1
    assert sent_messages[0]["To"] == "ops@supplysync.example"
    assert "[SupplySync HIGH]" in sent_messages[0]["Subject"]

    # Simulate SMTP outage -> marked failed
    client.post(
        "/api/v1/notifications",
        headers=headers,
        json={"domain": "finance", "severity": "critical", "title": "SMTP Down", "message": "Err", "channels": ["email"]},
    )

    def _failing_smtp(_cfg: EmailDeliveryConfig, _msg: EmailMessage) -> None:
        raise ConnectionError("SMTP relay unreachable")

    res_fail = dispatch_pending_emails(db_session, organization_id=org_id, smtp_sender=_failing_smtp)
    assert res_fail.failed_count == 1
    assert res_fail.attempts[0].status == "failed"
