"""Scheduled Reporting configuration, metric compilation, CSV export & execution service."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.core.logging import correlation_id_ctx
from app.models.auth import User
from app.models.automation import ScheduledReportConfig, ScheduledReportRun
from app.models.finance import InvoiceReconciliation, VendorPayment
from app.models.intelligence import DelayPredictionRecord
from app.models.shipment import Shipment
from app.schemas.automation import (
    BackgroundJobResponse,
    ScheduledReportCreate,
    ScheduledReportResponse,
    ScheduledReportRunResponse,
    ScheduledReportUpdate,
)
from app.services.analytics_service import (
    export_overview_csv,
    get_executive_bi_overview,
    get_inventory_bi_analytics,
    get_procurement_bi_analytics,
    get_supplier_comparative_analytics,
)
from app.services.auth_service import record_audit_event
from app.services.job_queue_service import enqueue_job
from app.services.notification_service import emit_notification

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


def _rows_to_csv(headers: list[str], rows: list[list[Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue()


def _compile_report_payload(
    db: Session, *, organization_id: str, report_type: str
) -> tuple[dict[str, Any], str, int]:
    """Compile tenant-scoped metrics and CSV artifact for the requested report_type."""
    if report_type == "executive_kpi":
        overview = get_executive_bi_overview(db, organization_id=organization_id)
        csv_text = export_overview_csv(overview)
        summary = overview.model_dump(mode="json")
        return summary, csv_text, len(csv_text.strip().splitlines()) - 1

    if report_type == "inventory_health":
        inv = get_inventory_bi_analytics(db, organization_id=organization_id)
        rows = [
            [
                w.warehouse_code,
                w.warehouse_name,
                w.total_skus,
                str(w.total_units_on_hand),
                str(w.inventory_valuation),
                w.capacity_utilization_pct,
                w.low_stock_skus,
                w.overstock_skus,
                w.turnover_ratio,
            ]
            for w in inv.warehouses
        ]
        csv_text = _rows_to_csv(
            [
                "warehouse_code",
                "warehouse_name",
                "total_skus",
                "units_on_hand",
                "valuation",
                "utilization_pct",
                "low_stock_skus",
                "overstock_skus",
                "turnover_ratio",
            ],
            rows,
        )
        return inv.model_dump(mode="json"), csv_text, len(rows)

    if report_type == "supplier_performance":
        sup = get_supplier_comparative_analytics(db, organization_id=organization_id)
        dumped = sup.model_dump(mode="json")
        items = dumped.get("suppliers", [])
        rows = [
            [
                it.get("supplier_code"),
                it.get("supplier_name"),
                it.get("tier"),
                it.get("on_time_delivery_pct"),
                it.get("quality_score"),
                it.get("total_spend"),
                it.get("risk_level"),
            ]
            for it in items
        ]
        csv_text = _rows_to_csv(
            ["supplier_code", "supplier_name", "tier", "on_time_pct", "quality_score", "total_spend", "risk_level"],
            rows,
        )
        return dumped, csv_text, len(rows)

    if report_type == "procurement_spend":
        proc = get_procurement_bi_analytics(db, organization_id=organization_id)
        rows = [
            [b.fiscal_year, b.department, str(b.allocated_amount), str(b.spent_amount), b.utilization_pct]
            for b in proc.budget_utilization
        ]
        csv_text = _rows_to_csv(
            ["fiscal_year", "department", "allocated_amount", "spent_amount", "utilization_pct"],
            rows,
        )
        return proc.model_dump(mode="json"), csv_text, len(rows)

    if report_type == "finance_payables":
        payments = db.scalars(
            select(VendorPayment).where(VendorPayment.organization_id == organization_id)
        ).all()
        reconciliations = db.scalars(
            select(InvoiceReconciliation).where(
                InvoiceReconciliation.organization_id == organization_id
            )
        ).all()
        rows = [
            [p.payment_number, str(p.amount), p.currency, p.payment_method, str(p.scheduled_date), p.status]
            for p in payments
        ]
        csv_text = _rows_to_csv(
            ["payment_number", "amount", "currency", "payment_method", "scheduled_date", "status"],
            rows,
        )
        summary = {
            "total_payments": len(payments),
            "pending_approval_count": sum(1 for p in payments if p.status == "pending_approval"),
            "paid_total": float(sum((p.amount for p in payments if p.status == "paid"), 0)),
            "reconciliations_count": len(reconciliations),
        }
        return summary, csv_text, len(rows)

    if report_type == "delay_risk":
        preds = db.scalars(
            select(DelayPredictionRecord).where(
                DelayPredictionRecord.organization_id == organization_id
            )
        ).all()
        shipments_delayed = db.scalars(
            select(Shipment).where(
                Shipment.organization_id == organization_id,
                Shipment.status.in_(("delayed", "exception")),
            )
        ).all()
        rows = [
            [
                p.carrier_name,
                p.origin_name,
                p.destination_name,
                round(p.delay_probability, 4),
                round(p.predicted_delay_hours, 2),
                p.risk_tier,
                round(p.confidence_score, 4),
            ]
            for p in preds
        ]
        csv_text = _rows_to_csv(
            ["carrier", "origin", "destination", "delay_probability", "predicted_delay_hours", "risk_tier", "confidence"],
            rows,
        )
        summary = {
            "prediction_count": len(preds),
            "high_risk_predictions": sum(1 for p in preds if p.risk_tier in {"high", "critical"}),
            "active_delayed_shipments": len(shipments_delayed),
        }
        return summary, csv_text, len(rows)

    raise ValidationDomainError(f"Unsupported scheduled report_type '{report_type}'")


def run_scheduled_report(
    db: Session,
    *,
    organization_id: str,
    report_id: str,
    actor: User | None = None,
    triggered_by: str = "manual",
) -> ScheduledReportRunResponse:
    """Compile and persist a ScheduledReportRun snapshot with CSV export and notification."""
    cfg = db.scalar(
        select(ScheduledReportConfig).where(
            ScheduledReportConfig.id == report_id,
            ScheduledReportConfig.organization_id == organization_id,
        )
    )
    if not cfg:
        raise NotFoundError("Scheduled report config not found")

    now = utc_now()
    corr_id = correlation_id_ctx.get()
    summary, csv_text, row_count = _compile_report_payload(
        db, organization_id=organization_id, report_type=cfg.report_type
    )

    run = ScheduledReportRun(
        organization_id=organization_id,
        report_config_id=cfg.id,
        report_type=cfg.report_type,
        status="completed",
        triggered_by=triggered_by,
        correlation_id=corr_id,
        row_count=row_count,
        summary_json=json.dumps(summary),
        csv_content=csv_text,
        completed_at=now,
    )
    db.add(run)
    db.flush()

    cfg.last_run_at = now
    if triggered_by == "schedule":
        cfg.next_run_at = compute_next_run_at(cfg.cadence, from_time=now)

    channels = json.loads(cfg.delivery_channels_json or '["in_app"]')
    emit_notification(
        db,
        organization_id=organization_id,
        domain="analytics",
        severity="info",
        title=f"Scheduled Report Ready: {cfg.name}",
        message=f"Generated {cfg.report_type} snapshot ({row_count} CSV rows).",
        channels=channels,
        metadata={"report_config_id": cfg.id, "report_run_id": run.id, "report_type": cfg.report_type},
    )
    if actor is not None:
        record_audit_event(
            db,
            organization_id=organization_id,
            actor_user_id=actor.id,
            action="automation.report.executed",
            entity_type="scheduled_report_run",
            entity_id=run.id,
            details={"report_config_id": cfg.id, "triggered_by": triggered_by, "row_count": row_count},
        )
    db.commit()
    db.refresh(run)
    return _run_to_response(run)


def enqueue_due_reports(
    db: Session, *, organization_id: str, actor: User | None = None
) -> list[BackgroundJobResponse]:
    """Find active reports whose next_run_at is due and enqueue idempotent worker jobs."""
    now = utc_now()
    due = db.scalars(
        select(ScheduledReportConfig).where(
            ScheduledReportConfig.organization_id == organization_id,
            ScheduledReportConfig.is_active.is_(True),
            ScheduledReportConfig.next_run_at <= now,
        )
    ).all()
    jobs: list[BackgroundJobResponse] = []
    window_key = now.strftime("%Y%m%d%H")
    for cfg in due:
        job = enqueue_job(
            db,
            organization_id=organization_id,
            job_type="generate_scheduled_report",
            payload={"report_config_id": cfg.id, "triggered_by": "schedule"},
            idempotency_key=f"sched-report:{cfg.id}:{window_key}",
            actor=actor,
        )
        jobs.append(job)
    return jobs


def get_report_run_csv(
    db: Session, *, organization_id: str, run_id: str
) -> tuple[str, str]:
    run = db.scalar(
        select(ScheduledReportRun).where(
            ScheduledReportRun.id == run_id,
            ScheduledReportRun.organization_id == organization_id,
        )
    )
    if not run:
        raise NotFoundError("Scheduled report run not found")
    filename = f"supplysync_{run.report_type}_{run.id[:8]}.csv"
    return filename, run.csv_content


def execute_report_job(
    db: Session, *, organization_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    """Background worker entrypoint for job_type='generate_scheduled_report'."""
    report_id = payload.get("report_config_id")
    if not report_id:
        raise ValidationDomainError("report_config_id is required in job payload")
    triggered_by = str(payload.get("triggered_by") or "schedule")
    run = run_scheduled_report(
        db,
        organization_id=organization_id,
        report_id=str(report_id),
        triggered_by=triggered_by,
    )
    return {
        "report_run_id": run.id,
        "report_type": run.report_type,
        "row_count": run.row_count,
        "status": run.status,
    }
