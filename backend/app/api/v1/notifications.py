"""Notifications, Preferences, and Delivery History REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.notifications import (
    ManualNotificationCreate,
    NotificationDeliveryAttemptResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)
from app.services.notification_service import (
    _msg_to_response,
    emit_notification,
    get_preference_response,
    get_unread_count,
    list_delivery_attempts,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    update_preference,
)

router = APIRouter(prefix="/notifications")


@router.get("", response_model=list[NotificationResponse])
def get_inbox(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(require_permissions("notifications:read")),
    db: Session = Depends(get_db),
) -> list[NotificationResponse]:
    return list_notifications(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        unread_only=unread_only,
    )


@router.post("", response_model=NotificationResponse | None, status_code=status.HTTP_201_CREATED)
def send_manual_notification(
    payload: ManualNotificationCreate,
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> NotificationResponse | None:
    msg = emit_notification(
        db,
        organization_id=current_user.organization_id,
        domain=payload.domain,
        severity=payload.severity,
        title=payload.title,
        message=payload.message,
        channels=list(payload.channels),
        recipient_user_id=payload.recipient_user_id,
    )
    db.commit()
    if msg is None:
        return None
    db.refresh(msg)
    return _msg_to_response(msg)


@router.get("/unread-count")
def read_unread_count(
    current_user: User = Depends(require_permissions("notifications:read")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    return {
        "unread_count": get_unread_count(
            db, organization_id=current_user.organization_id, user_id=current_user.id
        )
    }


@router.post("/{notification_id}/read", response_model=NotificationResponse)
def post_mark_read(
    notification_id: str,
    current_user: User = Depends(require_permissions("notifications:read")),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    return mark_notification_read(
        db, organization_id=current_user.organization_id, notification_id=notification_id
    )


@router.post("/read-all")
def post_mark_all_read(
    current_user: User = Depends(require_permissions("notifications:read")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    updated = mark_all_notifications_read(
        db, organization_id=current_user.organization_id, user_id=current_user.id
    )
    return {"marked_read": updated}


@router.get("/preferences", response_model=NotificationPreferenceResponse)
def get_preferences(
    current_user: User = Depends(require_permissions("notifications:read")),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    return get_preference_response(
        db, organization_id=current_user.organization_id, user_id=current_user.id
    )


@router.put("/preferences", response_model=NotificationPreferenceResponse)
def put_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    return update_preference(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/deliveries", response_model=list[NotificationDeliveryAttemptResponse])
def get_deliveries(
    channel: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permissions("notifications:read")),
    db: Session = Depends(get_db),
) -> list[NotificationDeliveryAttemptResponse]:
    return list_delivery_attempts(
        db,
        organization_id=current_user.organization_id,
        channel=channel,
        status_filter=status_filter,
    )
