"""Notifications, Preferences, and Delivery History REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.notifications import (
    EmailDeliveryConfigResponse,
    EmailDeliveryConfigUpdate,
    EmailDispatchBatchResponse,
    ManualNotificationCreate,
    NotificationDeliveryAttemptResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
    WebhookDispatchBatchResponse,
    WebhookEndpointCreate,
    WebhookEndpointResponse,
    WebhookEndpointUpdate,
)
from app.services.email_delivery_service import (
    dispatch_pending_emails,
    get_email_config_response,
    retry_delivery_attempt,
    update_email_config,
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
from app.services.webhook_dispatch_service import (
    create_webhook_endpoint,
    delete_webhook_endpoint,
    dispatch_pending_webhooks,
    list_webhook_endpoints,
    send_webhook_test_ping,
    update_webhook_endpoint,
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


@router.get("/webhooks", response_model=list[WebhookEndpointResponse])
def get_webhooks(
    current_user: User = Depends(require_permissions("notifications:read")),
    db: Session = Depends(get_db),
) -> list[WebhookEndpointResponse]:
    return list_webhook_endpoints(db, organization_id=current_user.organization_id)


@router.post("/webhooks", response_model=WebhookEndpointResponse, status_code=status.HTTP_201_CREATED)
def post_webhook(
    payload: WebhookEndpointCreate,
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> WebhookEndpointResponse:
    return create_webhook_endpoint(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.patch("/webhooks/{webhook_id}", response_model=WebhookEndpointResponse)
def patch_webhook(
    webhook_id: str,
    payload: WebhookEndpointUpdate,
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> WebhookEndpointResponse:
    return update_webhook_endpoint(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        webhook_id=webhook_id,
        payload=payload,
    )


@router.delete("/webhooks/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_webhook(
    webhook_id: str,
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> Response:
    delete_webhook_endpoint(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        webhook_id=webhook_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/webhooks/dispatch", response_model=WebhookDispatchBatchResponse)
def post_dispatch_webhooks(
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> WebhookDispatchBatchResponse:
    return dispatch_pending_webhooks(db, organization_id=current_user.organization_id)


@router.post("/webhooks/{webhook_id}/test", response_model=NotificationDeliveryAttemptResponse)
def post_test_webhook(
    webhook_id: str,
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> NotificationDeliveryAttemptResponse:
    return send_webhook_test_ping(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        webhook_id=webhook_id,
    )


@router.get("/email-config", response_model=EmailDeliveryConfigResponse)
def get_email_config(
    current_user: User = Depends(require_permissions("notifications:read")),
    db: Session = Depends(get_db),
) -> EmailDeliveryConfigResponse:
    return get_email_config_response(db, organization_id=current_user.organization_id)


@router.put("/email-config", response_model=EmailDeliveryConfigResponse)
def put_email_config(
    payload: EmailDeliveryConfigUpdate,
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> EmailDeliveryConfigResponse:
    return update_email_config(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/email/dispatch", response_model=EmailDispatchBatchResponse)
def post_dispatch_emails(
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> EmailDispatchBatchResponse:
    return dispatch_pending_emails(db, organization_id=current_user.organization_id)


@router.post("/deliveries/{attempt_id}/retry", response_model=NotificationDeliveryAttemptResponse)
def post_retry_delivery(
    attempt_id: str,
    current_user: User = Depends(require_permissions("notifications:write")),
    db: Session = Depends(get_db),
) -> NotificationDeliveryAttemptResponse:
    return retry_delivery_attempt(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        attempt_id=attempt_id,
    )
