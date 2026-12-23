"""Scheduled Reporting configuration CRUD & lifecycle service (foundation PR #88)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.automation import ScheduledReportConfig, ScheduledReportRun
from app.schemas.automation import (
    ScheduledReportCreate,
    ScheduledReportResponse,
    ScheduledReportRunResponse,
    ScheduledReportUpdate,
)
from app.services.auth_service import record_audit_event

VALID_CHANNELS = {"in_app", "email", "webhook"}


def compute_next_run_at(cadence: str, *, from_time: datetime | None = None) -> datetime:
    base = from_time or utc_now()
    if cadence == "daily":
        return base + timedelta(days=1)
    if cadence == "weekly":
        return base + timedelta(days=7)
    if cadence == "monthly":
        return base + timedelta(days=30)
    raise ValidationDomainError(f"Unsupported report cadence '{cadence}'")


def _cfg_to_response(row: ScheduledReportConfig) -> ScheduledReportResponse:
    return ScheduledReportResponse(
        id=row.id,
        organization_id=row.organization_id,
        name=row.name,
        report_type=row.report_type,
        cadence=row.cadence,
        delivery_channels=json.loads(row.delivery_channels_json or '["in_app"]'),
        recipients=json.loads(row.recipients_json or "[]"),
        is_active=row.is_active,
        next_run_at=row.next_run_at,
        last_run_at=row.last_run_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _run_to_response(row: ScheduledReportRun) -> ScheduledReportRunResponse:
    return ScheduledReportRunResponse(
        id=row.id,
        organization_id=row.organization_id,
        report_config_id=row.report_config_id,
        report_type=row.report_type,
        status=row.status,
        triggered_by=row.triggered_by,
        correlation_id=row.correlation_id,
        row_count=row.row_count,
        summary=json.loads(row.summary_json or "{}"),
        error_message=row.error_message,
        completed_at=row.completed_at,
        created_at=row.created_at,
    )


def _validate_channels(channels: list[str]) -> list[str]:
    clean = [c.strip().lower() for c in channels if c and c.strip()]
    if not clean or any(c not in VALID_CHANNELS for c in clean):
        raise ValidationDomainError(
            f"delivery_channels must contain valid values from {sorted(VALID_CHANNELS)}"
        )
    return list(dict.fromkeys(clean))


def list_scheduled_reports(
    db: Session, *, organization_id: str
) -> list[ScheduledReportResponse]:
    rows = db.scalars(
        select(ScheduledReportConfig)
        .where(ScheduledReportConfig.organization_id == organization_id)
        .order_by(ScheduledReportConfig.created_at.desc())
    ).all()
    return [_cfg_to_response(r) for r in rows]


def create_scheduled_report(
    db: Session, *, organization_id: str, actor: User, payload: ScheduledReportCreate
) -> ScheduledReportResponse:
    channels = _validate_channels(payload.delivery_channels)
    recipients = [r.strip() for r in payload.recipients if r and r.strip()]
    row = ScheduledReportConfig(
        organization_id=organization_id,
        name=payload.name.strip(),
        report_type=payload.report_type,
        cadence=payload.cadence,
        delivery_channels_json=json.dumps(channels),
        recipients_json=json.dumps(recipients),
        is_active=payload.is_active,
        next_run_at=compute_next_run_at(payload.cadence),
        created_by_user_id=actor.id,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="automation.report.created",
        entity_type="scheduled_report",
        entity_id=row.id,
        details={"report_type": row.report_type, "cadence": row.cadence},
    )
    db.commit()
    db.refresh(row)
    return _cfg_to_response(row)


def update_scheduled_report(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    report_id: str,
    payload: ScheduledReportUpdate,
) -> ScheduledReportResponse:
    row = db.scalar(
        select(ScheduledReportConfig).where(
            ScheduledReportConfig.id == report_id,
            ScheduledReportConfig.organization_id == organization_id,
        )
    )
    if not row:
        raise NotFoundError("Scheduled report config not found")
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.cadence is not None:
        row.cadence = payload.cadence
        row.next_run_at = compute_next_run_at(payload.cadence)
    if payload.delivery_channels is not None:
        row.delivery_channels_json = json.dumps(_validate_channels(payload.delivery_channels))
    if payload.recipients is not None:
        row.recipients_json = json.dumps([r.strip() for r in payload.recipients if r.strip()])
    if payload.is_active is not None:
        row.is_active = payload.is_active
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="automation.report.updated",
        entity_type="scheduled_report",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _cfg_to_response(row)


def delete_scheduled_report(
    db: Session, *, organization_id: str, actor: User, report_id: str
) -> None:
    row = db.scalar(
        select(ScheduledReportConfig).where(
            ScheduledReportConfig.id == report_id,
            ScheduledReportConfig.organization_id == organization_id,
        )
    )
    if not row:
        raise NotFoundError("Scheduled report config not found")
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="automation.report.deleted",
        entity_type="scheduled_report",
        entity_id=row.id,
    )
    db.delete(row)
    db.commit()


def list_report_runs(
    db: Session, *, organization_id: str, report_config_id: str | None = None
) -> list[ScheduledReportRunResponse]:
    stmt = select(ScheduledReportRun).where(
        ScheduledReportRun.organization_id == organization_id
    )
    if report_config_id:
        stmt = stmt.where(ScheduledReportRun.report_config_id == report_config_id)
    rows = db.scalars(stmt.order_by(ScheduledReportRun.created_at.desc()).limit(100)).all()
    return [_run_to_response(r) for r in rows]


def execute_report_job(
    db: Session, *, organization_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    """Stub dispatcher entry point filled out by execution & CSV compilation in PR #89."""
    return {"status": "scheduled_report_hook_ready", "payload": payload}
