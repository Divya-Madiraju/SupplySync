"""Webhook Subscription Management, HMAC-SHA256 Signing & Truthful HTTP Delivery Engine."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import secrets
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.core.logging import correlation_id_ctx
from app.models.auth import User
from app.models.notifications import (
    NotificationDeliveryAttempt,
    NotificationMessage,
    WebhookEndpoint,
)
from app.schemas.notifications import (
    NotificationDeliveryAttemptResponse,
    WebhookDispatchBatchResponse,
    WebhookEndpointCreate,
    WebhookEndpointResponse,
    WebhookEndpointUpdate,
)
from app.services.auth_service import record_audit_event
from app.services.notification_service import delivery_to_response


def validate_webhook_url(raw_url: str) -> str:
    """Enforce http/https URL and block loopback / link-local metadata SSRF targets."""
    url = raw_url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValidationDomainError("Webhook URL must be a valid http:// or https:// URL")
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254"}:
        raise ValidationDomainError(f"Webhook URL host '{host}' is blocked by SSRF policy")
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_private:
            raise ValidationDomainError(f"Private/loopback webhook IP '{host}' is blocked by SSRF policy")
    except ValueError:
        pass
    return url


def sign_webhook_payload(secret: str, timestamp: int, payload_bytes: bytes) -> str:
    signed_content = f"{timestamp}.".encode("utf-8") + payload_bytes
    digest = hmac.new(secret.encode("utf-8"), signed_content, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def _to_webhook_response(row: WebhookEndpoint) -> WebhookEndpointResponse:
    masked = f"{row.secret_hmac[:4]}...{row.secret_hmac[-4:]}" if len(row.secret_hmac) >= 8 else "****"
    return WebhookEndpointResponse(
        id=row.id,
        organization_id=row.organization_id,
        name=row.name,
        url=row.url,
        secret_preview=masked,
        subscribed_domains=json.loads(row.subscribed_domains_json),
        is_active=row.is_active,
        failure_count=row.failure_count,
        last_success_at=row.last_success_at,
        last_failure_at=row.last_failure_at,
        created_at=row.created_at,
    )


def create_webhook_endpoint(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: WebhookEndpointCreate,
) -> WebhookEndpointResponse:
    url = validate_webhook_url(payload.url)
    secret = payload.secret_hmac or f"whsec_{secrets.token_hex(16)}"
    row = WebhookEndpoint(
        organization_id=organization_id,
        name=payload.name.strip(),
        url=url,
        secret_hmac=secret,
        subscribed_domains_json=json.dumps(list(dict.fromkeys(payload.subscribed_domains or ["*"]))),
        is_active=payload.is_active,
        created_by_user_id=actor.id,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="notifications.webhook.created",
        entity_type="webhook_endpoint",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _to_webhook_response(row)


def list_webhook_endpoints(db: Session, *, organization_id: str) -> list[WebhookEndpointResponse]:
    rows = db.scalars(
        select(WebhookEndpoint)
        .where(WebhookEndpoint.organization_id == organization_id)
        .order_by(WebhookEndpoint.created_at.desc())
    ).all()
    return [_to_webhook_response(r) for r in rows]


def update_webhook_endpoint(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    webhook_id: str,
    payload: WebhookEndpointUpdate,
) -> WebhookEndpointResponse:
    row = db.scalar(
        select(WebhookEndpoint).where(
            WebhookEndpoint.id == webhook_id,
            WebhookEndpoint.organization_id == organization_id,
        )
    )
    if not row:
        raise NotFoundError("Webhook endpoint not found")
    data = payload.model_dump(exclude_unset=True)
    if "url" in data and data["url"]:
        data["url"] = validate_webhook_url(data["url"])
    if "subscribed_domains" in data:
        doms = data.pop("subscribed_domains") or ["*"]
        row.subscribed_domains_json = json.dumps(list(dict.fromkeys(doms)))
    for k, v in data.items():
        setattr(row, k, v)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="notifications.webhook.updated",
        entity_type="webhook_endpoint",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _to_webhook_response(row)


def delete_webhook_endpoint(
    db: Session, *, organization_id: str, actor: User, webhook_id: str
) -> None:
    row = db.scalar(
        select(WebhookEndpoint).where(
            WebhookEndpoint.id == webhook_id,
            WebhookEndpoint.organization_id == organization_id,
        )
    )
    if not row:
        raise NotFoundError("Webhook endpoint not found")
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="notifications.webhook.deleted",
        entity_type="webhook_endpoint",
        entity_id=row.id,
    )
    db.delete(row)
    db.commit()


def _send_http_webhook(
    client: httpx.Client,
    endpoint: WebhookEndpoint,
    body_bytes: bytes,
    correlation_id: str | None,
) -> tuple[str, int | None, str | None, str | None, int]:
    ts = int(time.time())
    sig = sign_webhook_payload(endpoint.secret_hmac, ts, body_bytes)
    headers = {
        "Content-Type": "application/json",
        "X-SupplySync-Signature": sig,
        "X-SupplySync-Timestamp": str(ts),
    }
    if correlation_id:
        headers["X-Correlation-ID"] = correlation_id
    t0 = time.perf_counter()
    try:
        resp = client.post(endpoint.url, content=body_bytes, headers=headers, timeout=5.0)
        latency = int((time.perf_counter() - t0) * 1000)
        excerpt = (resp.text or "")[:300]
        if 200 <= resp.status_code < 300:
            return "delivered", resp.status_code, excerpt, None, latency
        return "failed", resp.status_code, excerpt, f"HTTP {resp.status_code}", latency
    except Exception as exc:
        latency = int((time.perf_counter() - t0) * 1000)
        return "failed", None, None, str(exc)[:400], latency


def dispatch_pending_webhooks(
    db: Session,
    *,
    organization_id: str,
    http_client: httpx.Client | None = None,
) -> WebhookDispatchBatchResponse:
    """Deliver queued webhook attempts accurately recording real HTTP statuses & failures."""
    queued = db.scalars(
        select(NotificationDeliveryAttempt).where(
            NotificationDeliveryAttempt.organization_id == organization_id,
            NotificationDeliveryAttempt.channel == "webhook",
            NotificationDeliveryAttempt.status.in_(("queued", "retrying")),
        )
    ).all()
    endpoints = db.scalars(
        select(WebhookEndpoint).where(
            WebhookEndpoint.organization_id == organization_id,
            WebhookEndpoint.is_active.is_(True),
        )
    ).all()

    delivered = 0
    failed = 0
    skipped = 0
    results: list[NotificationDeliveryAttempt] = []
    now = datetime.now(timezone.utc)

    own_client = http_client is None
    client = httpx.Client() if own_client else http_client
    assert client is not None
    try:
        for attempt in queued:
            notif = db.scalar(
                select(NotificationMessage).where(NotificationMessage.id == attempt.notification_id)
            )
            if not notif:
                attempt.status = "failed"
                attempt.error_message = "Notification message not found"
                attempt.completed_at = now
                failed += 1
                results.append(attempt)
                continue

            matching = [
                ep
                for ep in endpoints
                if "*" in json.loads(ep.subscribed_domains_json)
                or notif.domain in json.loads(ep.subscribed_domains_json)
            ]
            if not matching:
                attempt.status = "skipped_unconfigured"
                attempt.error_message = "No active webhook endpoints subscribed for this domain"
                attempt.completed_at = now
                skipped += 1
                results.append(attempt)
                continue

            ep = matching[0]
            payload_obj = {
                "notification_id": notif.id,
                "organization_id": notif.organization_id,
                "domain": notif.domain,
                "severity": notif.severity,
                "title": notif.title,
                "message": notif.message,
                "created_at": notif.created_at.isoformat(),
            }
            body_bytes = json.dumps(payload_obj).encode("utf-8")
            status_str, http_st, excerpt, err, latency = _send_http_webhook(
                client, ep, body_bytes, attempt.correlation_id or correlation_id_ctx.get()
            )
            attempt.target = ep.url
            attempt.attempt_number = int(attempt.attempt_number or 0) + 1
            attempt.http_status = http_st
            attempt.response_excerpt = excerpt
            attempt.error_message = err
            attempt.latency_ms = latency
            attempt.completed_at = now
            if status_str == "delivered":
                attempt.status = "delivered"
                ep.last_success_at = now
                delivered += 1
            else:
                ep.failure_count = int(ep.failure_count or 0) + 1
                ep.last_failure_at = now
                attempt.status = "dead_letter" if attempt.attempt_number >= 3 else "failed"
                failed += 1
            results.append(attempt)
    finally:
        if own_client:
            client.close()

    db.commit()
    return WebhookDispatchBatchResponse(
        processed_count=len(results),
        delivered_count=delivered,
        failed_count=failed,
        skipped_count=skipped,
        attempts=[delivery_to_response(r) for r in results],
    )


def send_webhook_test_ping(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    webhook_id: str,
    http_client: httpx.Client | None = None,
) -> NotificationDeliveryAttemptResponse:
    ep = db.scalar(
        select(WebhookEndpoint).where(
            WebhookEndpoint.id == webhook_id,
            WebhookEndpoint.organization_id == organization_id,
        )
    )
    if not ep:
        raise NotFoundError("Webhook endpoint not found")

    corr_id = correlation_id_ctx.get()
    now = datetime.now(timezone.utc)
    msg = NotificationMessage(
        organization_id=organization_id,
        domain="system",
        severity="info",
        title="SupplySync Webhook Verification Ping",
        message=f"Signed verification ping triggered by {actor.email}.",
        metadata_json="{}",
        is_read=True,
        correlation_id=corr_id,
    )
    db.add(msg)
    db.flush()

    body_bytes = json.dumps(
        {
            "event": "webhook.test_ping",
            "organization_id": organization_id,
            "webhook_id": ep.id,
        }
    ).encode("utf-8")

    own_client = http_client is None
    client = httpx.Client() if own_client else http_client
    assert client is not None
    try:
        status_str, http_st, excerpt, err, latency = _send_http_webhook(client, ep, body_bytes, corr_id)
    finally:
        if own_client:
            client.close()

    attempt = NotificationDeliveryAttempt(
        organization_id=organization_id,
        notification_id=msg.id,
        channel="webhook",
        target=ep.url,
        status=status_str,
        attempt_number=1,
        http_status=http_st,
        response_excerpt=excerpt,
        error_message=err,
        latency_ms=latency,
        correlation_id=corr_id,
        completed_at=now,
    )
    if status_str == "delivered":
        ep.last_success_at = now
    else:
        ep.failure_count = int(ep.failure_count or 0) + 1
        ep.last_failure_at = now
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return delivery_to_response(attempt)
