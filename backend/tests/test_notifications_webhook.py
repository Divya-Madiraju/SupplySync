"""Tests for Webhook Subscriptions, SSRF Blocking, HMAC Signing & Truthful Delivery Outcomes (PR #81)."""

from __future__ import annotations

import hmac
import hashlib

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.webhook_dispatch_service import dispatch_pending_webhooks


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Webhook Org",
            "organization_slug": "webhook-org",
            "admin_full_name": "Webhook Admin",
            "admin_email": "wh@example.com",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_webhook_ssrf_block_hmac_delivery_and_failure_tracking(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client)

    # SSRF check: loopback & metadata IP blocked
    bad_wh = client.post(
        "/api/v1/notifications/webhooks",
        headers=headers,
        json={"name": "Blocked SSRF", "url": "http://127.0.0.1:8080/hook"},
    )
    assert bad_wh.status_code == 422

    # Unconfigured dispatch marks queued attempt as skipped_unconfigured (not delivered)
    client.post(
        "/api/v1/notifications",
        headers=headers,
        json={"domain": "inventory", "severity": "high", "title": "Test 1", "message": "No endpoint yet", "channels": ["webhook"]},
    )
    skip_res = client.post("/api/v1/notifications/webhooks/dispatch", headers=headers)
    assert skip_res.status_code == 200
    assert skip_res.json()["skipped_count"] == 1
    assert skip_res.json()["delivered_count"] == 0

    # Register valid external webhook endpoint
    wh_secret = "supersecret_key_12345"
    wh = client.post(
        "/api/v1/notifications/webhooks",
        headers=headers,
        json={
            "name": "Ops Receiver",
            "url": "https://hooks.supplysync-partner.example/events",
            "secret_hmac": wh_secret,
            "subscribed_domains": ["shipment"],
        },
    )
    assert wh.status_code == 201
    org_id = wh.json()["organization_id"]

    # Emit notification & deliver via MockTransport verifying HMAC signature
    client.post(
        "/api/v1/notifications",
        headers=headers,
        json={"domain": "shipment", "severity": "critical", "title": "Delay Spike", "message": "Custom hold", "channels": ["webhook"]},
    )

    captured_sig: list[str] = []

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        sig_hdr = request.headers.get("X-SupplySync-Signature", "")
        ts_hdr = request.headers.get("X-SupplySync-Timestamp", "")
        captured_sig.append(sig_hdr)
        expected = hmac.new(
            wh_secret.encode("utf-8"),
            f"{ts_hdr}.".encode("utf-8") + request.content,
            hashlib.sha256,
        ).hexdigest()
        assert f"v1={expected}" in sig_hdr
        return httpx.Response(200, json={"received": True})

    with httpx.Client(transport=httpx.MockTransport(_ok_handler)) as mock_http:
        res_ok = dispatch_pending_webhooks(db_session, organization_id=org_id, http_client=mock_http)
        assert res_ok.delivered_count == 1
        assert res_ok.failed_count == 0
    assert len(captured_sig) == 1

    # Emit another & simulate 500 server error -> honestly recorded as 'failed'
    client.post(
        "/api/v1/notifications",
        headers=headers,
        json={"domain": "shipment", "severity": "high", "title": "Fail Case", "message": "500 test", "channels": ["webhook"]},
    )
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(500, text="boom"))) as mock_err:
        res_err = dispatch_pending_webhooks(db_session, organization_id=org_id, http_client=mock_err)
        assert res_err.failed_count == 1
        assert res_err.attempts[0].status == "failed"
        assert res_err.attempts[0].http_status == 500
