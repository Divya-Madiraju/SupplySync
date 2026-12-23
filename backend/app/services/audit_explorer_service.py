"""Enterprise Audit Explorer, compliance analytics, and safe CSV export service."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy import Select, String, cast, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import AuditLog
from app.schemas.auth import (
    AuditActorSummary,
    AuditAnalyticsResponse,
    AuditCountBreakdown,
    AuditRetentionSummary,
)
from app.services.auth_service import record_audit_event

DEFAULT_RETENTION_DAYS = 2555  # 7-year enterprise audit retention standard
MAX_EXPORT_ROWS = 10_000
_CSV_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _to_utc_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula-injection payloads in exported CSV cells."""
    if value is None:
        return ""
    text = value if isinstance(value, str) else str(value)
    if text and text[0] in _CSV_DANGEROUS_PREFIXES:
        return "'" + text
    return text


def build_audit_query(
    *,
    organization_id: str,
    action: str | None = None,
    actor_user_id: str | None = None,
    entity_type: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    search: str | None = None,
) -> Select[tuple[AuditLog]]:
    """Build a strictly tenant-scoped SQLAlchemy select statement for audit logs."""
    stmt = select(AuditLog).where(AuditLog.organization_id == organization_id)

    if action:
        stmt = stmt.where(AuditLog.action == action.strip())
    if actor_user_id:
        stmt = stmt.where(AuditLog.actor_user_id == actor_user_id.strip())
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type.strip())
    if start_date:
        start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        stmt = stmt.where(AuditLog.created_at >= start_dt)
    if end_date:
        end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc)
        stmt = stmt.where(AuditLog.created_at <= end_dt)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                AuditLog.action.ilike(term),
                AuditLog.entity_type.ilike(term),
                AuditLog.entity_id.ilike(term),
                AuditLog.ip_address.ilike(term),
                AuditLog.notes.ilike(term),
                cast(AuditLog.details, String).ilike(term),
            )
        )

    return stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())


def list_audit_logs_filtered(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    action: str | None = None,
    actor_user_id: str | None = None,
    entity_type: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    search: str | None = None,
) -> tuple[list[AuditLog], PaginationMeta]:
    """List tenant-scoped audit logs with enterprise investigation filters."""
    stmt = build_audit_query(
        organization_id=organization_id,
        action=action,
        actor_user_id=actor_user_id,
        entity_type=entity_type,
        start_date=start_date,
        end_date=end_date,
        search=search,
    )
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta


def get_audit_log_detail(db: Session, *, organization_id: str, audit_id: str) -> AuditLog:
    """Retrieve one tenant-scoped audit event record."""
    row = db.execute(
        select(AuditLog).where(
            AuditLog.id == audit_id,
            AuditLog.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Audit log record not found")
    return row


def get_audit_analytics(
    db: Session,
    *,
    organization_id: str,
    retention_days: int = DEFAULT_RETENTION_DAYS,
) -> AuditAnalyticsResponse:
    """Compute tenant-scoped audit retention summary and activity distributions."""
    rows = list(
        db.execute(
            select(AuditLog)
            .where(AuditLog.organization_id == organization_id)
            .order_by(AuditLog.created_at.desc())
        )
        .scalars()
        .all()
    )
    now = datetime.now(timezone.utc)
    cutoff_24h = now - timedelta(hours=24)
    cutoff_7d = now - timedelta(days=7)
    cutoff_30d = now - timedelta(days=30)
    cutoff_retention = now - timedelta(days=retention_days)

    events_24h = 0
    events_7d = 0
    events_30d = 0
    within_retention = 0
    timestamps: list[datetime] = []
    action_counts: Counter[str] = Counter()
    entity_counts: Counter[str] = Counter()
    actor_counts: Counter[str | None] = Counter()

    for row in rows:
        created = _to_utc_aware(row.created_at)
        timestamps.append(created)
        if created >= cutoff_24h:
            events_24h += 1
        if created >= cutoff_7d:
            events_7d += 1
        if created >= cutoff_30d:
            events_30d += 1
        if created >= cutoff_retention:
            within_retention += 1
        action_counts[row.action] += 1
        entity_counts[row.entity_type] += 1
        actor_counts[row.actor_user_id] += 1

    retention = AuditRetentionSummary(
        organization_id=organization_id,
        retention_policy_days=retention_days,
        immutability_mode="append_only_enforced_by_api",
        oldest_event_at=min(timestamps) if timestamps else None,
        newest_event_at=max(timestamps) if timestamps else None,
        total_events=len(rows),
        events_within_retention=within_retention,
    )

    return AuditAnalyticsResponse(
        total_events=len(rows),
        events_last_24h=events_24h,
        events_last_7d=events_7d,
        events_last_30d=events_30d,
        retention=retention,
        actions_breakdown=[
            AuditCountBreakdown(key=k, count=v) for k, v in action_counts.most_common(12)
        ],
        entity_types_breakdown=[
            AuditCountBreakdown(key=k, count=v) for k, v in entity_counts.most_common(12)
        ],
        top_actors=[
            AuditActorSummary(actor_user_id=k, event_count=v)
            for k, v in actor_counts.most_common(10)
        ],
    )


def export_audit_logs_csv(
    db: Session,
    *,
    organization_id: str,
    exporter_user_id: str,
    action: str | None = None,
    actor_user_id: str | None = None,
    entity_type: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    search: str | None = None,
    ip_address: str | None = None,
) -> tuple[str, str]:
    """Export filtered tenant audit logs to formula-safe CSV and record the export event."""
    stmt = build_audit_query(
        organization_id=organization_id,
        action=action,
        actor_user_id=actor_user_id,
        entity_type=entity_type,
        start_date=start_date,
        end_date=end_date,
        search=search,
    ).limit(MAX_EXPORT_ROWS)
    rows = list(db.execute(stmt).scalars().all())
    generated_at = datetime.now(timezone.utc).isoformat()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "export_generated_at",
            "organization_id",
            "audit_id",
            "created_at",
            "actor_user_id",
            "action",
            "entity_type",
            "entity_id",
            "ip_address",
            "notes",
            "details_json",
        ]
    )
    for row in rows:
        details_str = json.dumps(row.details, sort_keys=True) if row.details is not None else ""
        writer.writerow(
            [
                sanitize_csv_cell(generated_at),
                sanitize_csv_cell(row.organization_id),
                sanitize_csv_cell(row.id),
                sanitize_csv_cell(_to_utc_aware(row.created_at).isoformat()),
                sanitize_csv_cell(row.actor_user_id or ""),
                sanitize_csv_cell(row.action),
                sanitize_csv_cell(row.entity_type),
                sanitize_csv_cell(row.entity_id or ""),
                sanitize_csv_cell(row.ip_address or ""),
                sanitize_csv_cell(row.notes or ""),
                sanitize_csv_cell(details_str),
            ]
        )

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=exporter_user_id,
        action="audit.exported",
        entity_type="audit_log",
        details={
            "exported_rows": len(rows),
            "filters": {
                "action": action,
                "actor_user_id": actor_user_id,
                "entity_type": entity_type,
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
                "search": search,
            },
            "generated_at": generated_at,
        },
        ip_address=ip_address,
    )
    db.commit()
    return buf.getvalue(), generated_at
