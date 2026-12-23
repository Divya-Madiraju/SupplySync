"""Email-ready notification transport & retry workflow (honestly reports unconfigured/failed SMTP)."""

from __future__ import annotations

import smtplib
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.notifications import (
    EmailDeliveryConfig,
    NotificationDeliveryAttempt,
    NotificationMessage,
)
from app.schemas.notifications import (
    EmailDeliveryConfigResponse,
    EmailDeliveryConfigUpdate,
    EmailDispatchBatchResponse,
    NotificationDeliveryAttemptResponse,
)
from app.services.auth_service import record_audit_event
from app.services.notification_service import delivery_to_response

SmtpSender = Callable[[EmailDeliveryConfig, EmailMessage], None]


def _cfg_to_response(row: EmailDeliveryConfig) -> EmailDeliveryConfigResponse:
    return EmailDeliveryConfigResponse(
        id=row.id,
        organization_id=row.organization_id,
        smtp_host=row.smtp_host,
        smtp_port=row.smtp_port,
        smtp_username=row.smtp_username,
        has_password=bool(row.smtp_password),
        use_tls=row.use_tls,
        from_address=row.from_address,
        is_enabled=row.is_enabled,
        updated_at=row.updated_at,
    )


def get_or_create_email_config(db: Session, *, organization_id: str) -> EmailDeliveryConfig:
    row = db.scalar(
        select(EmailDeliveryConfig).where(EmailDeliveryConfig.organization_id == organization_id)
    )
    if row is None:
        settings = get_settings()
        row = EmailDeliveryConfig(
            organization_id=organization_id,
            smtp_host=settings.smtp_host,
            smtp_port=settings.smtp_port,
            from_address=settings.smtp_from_address,
            use_tls=True,
            is_enabled=bool(settings.smtp_host),
        )
        db.add(row)
        db.flush()
    return row


def get_email_config_response(db: Session, *, organization_id: str) -> EmailDeliveryConfigResponse:
    row = get_or_create_email_config(db, organization_id=organization_id)
    db.commit()
    db.refresh(row)
    return _cfg_to_response(row)


def update_email_config(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: EmailDeliveryConfigUpdate,
) -> EmailDeliveryConfigResponse:
    row = get_or_create_email_config(db, organization_id=organization_id)
    row.smtp_host = payload.smtp_host.strip() if payload.smtp_host else None
    row.smtp_port = payload.smtp_port
    row.smtp_username = payload.smtp_username
    if payload.smtp_password is not None:
        row.smtp_password = payload.smtp_password
    row.use_tls = payload.use_tls
    row.from_address = payload.from_address.strip()
    row.is_enabled = payload.is_enabled
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="notifications.email_config.updated",
        entity_type="email_delivery_config",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _cfg_to_response(row)


def build_notification_email(
    from_addr: str, to_addr: str, notif: NotificationMessage
) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = f"[SupplySync {notif.severity.upper()}] {notif.title}"
    msg["From"] = from_addr
    msg["To"] = to_addr
    if notif.correlation_id:
        msg["X-Correlation-ID"] = notif.correlation_id
    msg.set_content(
        f"Domain: {notif.domain}\nSeverity: {notif.severity}\n\n{notif.message}\n\nNotification ID: {notif.id}"
    )
    return msg


def _default_smtp_send(cfg: EmailDeliveryConfig, msg: EmailMessage) -> None:
    assert cfg.smtp_host
    with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=5) as server:
        if cfg.use_tls:
            server.starttls()
        if cfg.smtp_username and cfg.smtp_password:
            server.login(cfg.smtp_username, cfg.smtp_password)
        server.send_message(msg)


def dispatch_pending_emails(
    db: Session,
    *,
    organization_id: str,
    smtp_sender: SmtpSender | None = None,
) -> EmailDispatchBatchResponse:
    """Process queued/retrying email attempts without faking delivery when SMTP is disabled or down."""
    queued = db.scalars(
        select(NotificationDeliveryAttempt).where(
            NotificationDeliveryAttempt.organization_id == organization_id,
            NotificationDeliveryAttempt.channel == "email",
            NotificationDeliveryAttempt.status.in_(("queued", "retrying")),
        )
    ).all()
    cfg = get_or_create_email_config(db, organization_id=organization_id)
    sender = smtp_sender or _default_smtp_send
    now = datetime.now(timezone.utc)

    delivered = 0
    failed = 0
    skipped = 0
    results: list[NotificationDeliveryAttempt] = []

    for attempt in queued:
        notif = db.scalar(
            select(NotificationMessage).where(NotificationMessage.id == attempt.notification_id)
        )
        if not notif:
            attempt.status = "failed"
            attempt.error_message = "Notification record not found"
            attempt.completed_at = now
            failed += 1
            results.append(attempt)
            continue

        if not cfg.is_enabled or not cfg.smtp_host:
            attempt.status = "skipped_unconfigured"
            attempt.error_message = "SMTP delivery is disabled or host is unconfigured"
            attempt.completed_at = now
            skipped += 1
            results.append(attempt)
            continue

        if not attempt.target or "@" not in attempt.target:
            attempt.status = "failed"
            attempt.error_message = f"Invalid recipient email address '{attempt.target}'"
            attempt.completed_at = now
            failed += 1
            results.append(attempt)
            continue

        email_msg = build_notification_email(cfg.from_address, attempt.target, notif)
        t0 = time.perf_counter()
        attempt.attempt_number = int(attempt.attempt_number or 0) + 1
        try:
            sender(cfg, email_msg)
            attempt.status = "delivered"
            attempt.response_excerpt = "Accepted by SMTP relay"
            attempt.error_message = None
            delivered += 1
        except Exception as exc:
            attempt.status = "dead_letter" if attempt.attempt_number >= 3 else "failed"
            attempt.error_message = str(exc)[:400]
            failed += 1
        attempt.latency_ms = int((time.perf_counter() - t0) * 1000)
        attempt.completed_at = now
        results.append(attempt)

    db.commit()
    return EmailDispatchBatchResponse(
        processed_count=len(results),
        delivered_count=delivered,
        failed_count=failed,
        skipped_unconfigured_count=skipped,
        attempts=[delivery_to_response(r) for r in results],
    )


def retry_delivery_attempt(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    attempt_id: str,
) -> NotificationDeliveryAttemptResponse:
    """Re-queue a failed or dead_letter delivery attempt for replay."""
    attempt = db.scalar(
        select(NotificationDeliveryAttempt).where(
            NotificationDeliveryAttempt.id == attempt_id,
            NotificationDeliveryAttempt.organization_id == organization_id,
        )
    )
    if not attempt:
        raise NotFoundError("Delivery attempt not found")
    if attempt.status not in {"failed", "dead_letter", "skipped_unconfigured"}:
        raise ValidationDomainError(f"Delivery attempt in status '{attempt.status}' cannot be retried")

    attempt.status = "retrying"
    attempt.error_message = None
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="notifications.delivery.requeued",
        entity_type="notification_delivery_attempt",
        entity_id=attempt.id,
    )
    db.commit()
    db.refresh(attempt)
    return delivery_to_response(attempt)
