"""Notification Engine service layer for in-app inbox, preferences, and delivery attempt tracking."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.logging import correlation_id_ctx
from app.models.auth import User
from app.models.notifications import (
    NotificationDeliveryAttempt,
    NotificationMessage,
    NotificationPreference,
)
from app.schemas.notifications import (
    NotificationDeliveryAttemptResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)
from app.services.auth_service import record_audit_event

_SEVERITY_RANK = {"info": 0, "warning": 1, "high": 2, "critical": 3}


def _pref_to_response(row: NotificationPreference) -> NotificationPreferenceResponse:
    return NotificationPreferenceResponse(
        id=row.id,
        organization_id=row.organization_id,
        user_id=row.user_id,
        in_app_enabled=row.in_app_enabled,
        webhook_enabled=row.webhook_enabled,
        email_enabled=row.email_enabled,
        email_address=row.email_address,
        min_severity=row.min_severity,
        muted_domains=json.loads(row.muted_domains_json),
        updated_at=row.updated_at,
    )


def _msg_to_response(row: NotificationMessage) -> NotificationResponse:
    return NotificationResponse(
        id=row.id,
        organization_id=row.organization_id,
        recipient_user_id=row.recipient_user_id,
        alert_event_id=row.alert_event_id,
        domain=row.domain,
        severity=row.severity,
        title=row.title,
        message=row.message,
        metadata=json.loads(row.metadata_json),
        is_read=row.is_read,
        read_at=row.read_at,
        correlation_id=row.correlation_id,
        created_at=row.created_at,
    )


def delivery_to_response(row: NotificationDeliveryAttempt) -> NotificationDeliveryAttemptResponse:
    return NotificationDeliveryAttemptResponse(
        id=row.id,
        organization_id=row.organization_id,
        notification_id=row.notification_id,
        channel=row.channel,
        target=row.target,
        status=row.status,
        attempt_number=row.attempt_number,
        http_status=row.http_status,
        response_excerpt=row.response_excerpt,
        error_message=row.error_message,
        latency_ms=row.latency_ms,
        correlation_id=row.correlation_id,
        created_at=row.created_at,
        completed_at=row.completed_at,
    )


def get_or_create_preference(
    db: Session,
    *,
    organization_id: str,
    user_id: str | None = None,
) -> NotificationPreference:
    row = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.organization_id == organization_id,
            NotificationPreference.user_id == user_id,
        )
    )
    if row is None:
        row = NotificationPreference(
            organization_id=organization_id,
            user_id=user_id,
            in_app_enabled=True,
            webhook_enabled=True,
            email_enabled=False,
            min_severity="info",
            muted_domains_json="[]",
        )
        db.add(row)
        db.flush()
    return row


def get_preference_response(
    db: Session, *, organization_id: str, user_id: str
) -> NotificationPreferenceResponse:
    pref = get_or_create_preference(db, organization_id=organization_id, user_id=user_id)
    db.commit()
    db.refresh(pref)
    return _pref_to_response(pref)


def update_preference(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: NotificationPreferenceUpdate,
) -> NotificationPreferenceResponse:
    pref = get_or_create_preference(db, organization_id=organization_id, user_id=actor.id)
    data = payload.model_dump(exclude_unset=True)
    if "muted_domains" in data:
        muted = data.pop("muted_domains") or []
        pref.muted_domains_json = json.dumps(list(dict.fromkeys(muted)))
    for k, v in data.items():
        setattr(pref, k, v)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="notifications.preference.updated",
        entity_type="notification_preference",
        entity_id=pref.id,
    )
    db.commit()
    db.refresh(pref)
    return _pref_to_response(pref)


def emit_notification(
    db: Session,
    *,
    organization_id: str,
    domain: str,
    severity: str,
    title: str,
    message: str,
    channels: list[str] | None = None,
    recipient_user_id: str | None = None,
    alert_event_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> NotificationMessage | None:
    """Create a persistent notification honoring org/user preferences and queue external channels honestly."""
    pref = get_or_create_preference(
        db, organization_id=organization_id, user_id=recipient_user_id
    )
    muted = set(json.loads(pref.muted_domains_json))
    if domain in muted:
        return None
    if _SEVERITY_RANK.get(severity, 0) < _SEVERITY_RANK.get(pref.min_severity, 0):
        return None

    corr_id = correlation_id_ctx.get()
    now = datetime.now(timezone.utc)
    msg = NotificationMessage(
        organization_id=organization_id,
        recipient_user_id=recipient_user_id,
        alert_event_id=alert_event_id,
        domain=domain,
        severity=severity,
        title=title[:200],
        message=message,
        metadata_json=json.dumps(metadata or {}),
        is_read=False,
        correlation_id=corr_id,
    )
    db.add(msg)
    db.flush()

    requested_channels = list(dict.fromkeys(channels or ["in_app"]))
    for ch in requested_channels:
        if ch == "in_app" and pref.in_app_enabled:
            db.add(
                NotificationDeliveryAttempt(
                    organization_id=organization_id,
                    notification_id=msg.id,
                    channel="in_app",
                    target=recipient_user_id or "organization_inbox",
                    status="delivered",
                    attempt_number=1,
                    latency_ms=1,
                    correlation_id=corr_id,
                    completed_at=now,
                )
            )
        elif ch == "webhook" and pref.webhook_enabled:
            db.add(
                NotificationDeliveryAttempt(
                    organization_id=organization_id,
                    notification_id=msg.id,
                    channel="webhook",
                    target="pending_webhook_dispatch",
                    status="queued",
                    attempt_number=0,
                    correlation_id=corr_id,
                )
            )
        elif ch == "email":
            targets: list[str] = []
            if pref.email_enabled:
                targets.append(pref.email_address or "unconfigured_recipient")
            elif recipient_user_id is None:
                opted_in = db.scalars(
                    select(NotificationPreference).where(
                        NotificationPreference.organization_id == organization_id,
                        NotificationPreference.email_enabled.is_(True),
                    )
                ).all()
                for op in opted_in:
                    if op.email_address:
                        targets.append(op.email_address)
            for tgt in list(dict.fromkeys(targets)):
                db.add(
                    NotificationDeliveryAttempt(
                        organization_id=organization_id,
                        notification_id=msg.id,
                        channel="email",
                        target=tgt,
                        status="queued",
                        attempt_number=0,
                        correlation_id=corr_id,
                    )
                )
    return msg


def list_notifications(
    db: Session,
    *,
    organization_id: str,
    user_id: str,
    unread_only: bool = False,
) -> list[NotificationResponse]:
    stmt = select(NotificationMessage).where(
        NotificationMessage.organization_id == organization_id,
        (NotificationMessage.recipient_user_id.is_(None))
        | (NotificationMessage.recipient_user_id == user_id),
    )
    if unread_only:
        stmt = stmt.where(NotificationMessage.is_read.is_(False))
    rows = db.scalars(stmt.order_by(NotificationMessage.created_at.desc()).limit(100)).all()
    return [_msg_to_response(r) for r in rows]


def get_unread_count(db: Session, *, organization_id: str, user_id: str) -> int:
    rows = db.scalars(
        select(NotificationMessage.id).where(
            NotificationMessage.organization_id == organization_id,
            NotificationMessage.is_read.is_(False),
            (NotificationMessage.recipient_user_id.is_(None))
            | (NotificationMessage.recipient_user_id == user_id),
        )
    ).all()
    return len(rows)


def mark_notification_read(
    db: Session, *, organization_id: str, notification_id: str
) -> NotificationResponse:
    row = db.scalar(
        select(NotificationMessage).where(
            NotificationMessage.id == notification_id,
            NotificationMessage.organization_id == organization_id,
        )
    )
    if not row:
        raise NotFoundError("Notification not found")
    row.is_read = True
    row.read_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _msg_to_response(row)


def mark_all_notifications_read(
    db: Session, *, organization_id: str, user_id: str
) -> int:
    rows = db.scalars(
        select(NotificationMessage).where(
            NotificationMessage.organization_id == organization_id,
            NotificationMessage.is_read.is_(False),
            (NotificationMessage.recipient_user_id.is_(None))
            | (NotificationMessage.recipient_user_id == user_id),
        )
    ).all()
    now = datetime.now(timezone.utc)
    for r in rows:
        r.is_read = True
        r.read_at = now
    db.commit()
    return len(rows)


def list_delivery_attempts(
    db: Session,
    *,
    organization_id: str,
    channel: str | None = None,
    status_filter: str | None = None,
) -> list[NotificationDeliveryAttemptResponse]:
    stmt = select(NotificationDeliveryAttempt).where(
        NotificationDeliveryAttempt.organization_id == organization_id
    )
    if channel:
        stmt = stmt.where(NotificationDeliveryAttempt.channel == channel)
    if status_filter:
        stmt = stmt.where(NotificationDeliveryAttempt.status == status_filter)
    rows = db.scalars(
        stmt.order_by(NotificationDeliveryAttempt.created_at.desc()).limit(100)
    ).all()
    return [delivery_to_response(r) for r in rows]
