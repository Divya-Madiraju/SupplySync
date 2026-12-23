"""Warehouse Labor, Shift Scheduling & Operational Productivity service layer."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.labor import (
    WarehouseShift,
    WarehouseWorker,
    WorkerProductivityRecord,
    WorkerShiftAssignment,
)
from app.models.warehouse_inventory import Warehouse, WarehouseTask
from app.schemas.labor import (
    WarehouseLaborAnalyticsResponse,
    WarehouseShiftCreate,
    WarehouseWorkerCreate,
    WorkerAssignmentCompleteRequest,
    WorkerAssignmentCreate,
    WorkerProductivityIndicator,
)
from app.services.auth_service import record_audit_event


def _require_warehouse(db: Session, *, organization_id: str, warehouse_id: str) -> Warehouse:
    wh = db.scalar(
        select(Warehouse).where(
            Warehouse.id == warehouse_id, Warehouse.organization_id == organization_id
        )
    )
    if not wh:
        raise NotFoundError("Warehouse not found")
    return wh


def list_workers(
    db: Session, *, organization_id: str, warehouse_id: str | None = None
) -> list[WarehouseWorker]:
    stmt = select(WarehouseWorker).where(WarehouseWorker.organization_id == organization_id)
    if warehouse_id:
        stmt = stmt.where(WarehouseWorker.warehouse_id == warehouse_id)
    return db.scalars(stmt.order_by(WarehouseWorker.full_name.asc())).all()


def create_worker(
    db: Session, *, organization_id: str, actor: User, payload: WarehouseWorkerCreate
) -> WarehouseWorker:
    _require_warehouse(db, organization_id=organization_id, warehouse_id=payload.warehouse_id)
    code = payload.worker_code.strip().upper()
    dup = db.scalar(
        select(WarehouseWorker.id).where(
            WarehouseWorker.organization_id == organization_id,
            WarehouseWorker.worker_code == code,
        )
    )
    if dup:
        raise ConflictError("Worker code already exists")

    worker = WarehouseWorker(
        organization_id=organization_id,
        warehouse_id=payload.warehouse_id,
        user_id=payload.user_id,
        worker_code=code,
        full_name=payload.full_name.strip(),
        role_specialty=payload.role_specialty,
        hourly_capacity_units=payload.hourly_capacity_units,
        is_active=True,
    )
    db.add(worker)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="labor.worker.created",
        entity_type="warehouse_worker",
        entity_id=worker.id,
        details={"worker_code": code, "warehouse_id": payload.warehouse_id},
    )
    db.commit()
    db.refresh(worker)
    return worker


def list_shifts(
    db: Session, *, organization_id: str, warehouse_id: str | None = None
) -> list[WarehouseShift]:
    stmt = select(WarehouseShift).where(WarehouseShift.organization_id == organization_id)
    if warehouse_id:
        stmt = stmt.where(WarehouseShift.warehouse_id == warehouse_id)
    return db.scalars(stmt.order_by(WarehouseShift.shift_date.desc(), WarehouseShift.start_hour.asc())).all()


def create_shift(
    db: Session, *, organization_id: str, actor: User, payload: WarehouseShiftCreate
) -> WarehouseShift:
    _require_warehouse(db, organization_id=organization_id, warehouse_id=payload.warehouse_id)
    if payload.start_hour == payload.end_hour:
        raise ValidationDomainError("Shift start_hour and end_hour cannot be identical")

    shift = WarehouseShift(
        organization_id=organization_id,
        warehouse_id=payload.warehouse_id,
        shift_name=payload.shift_name.strip(),
        shift_date=payload.shift_date,
        start_hour=payload.start_hour,
        end_hour=payload.end_hour,
        planned_headcount=payload.planned_headcount,
        sla_target_minutes=payload.sla_target_minutes,
        status="scheduled",
    )
    db.add(shift)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="labor.shift.created",
        entity_type="warehouse_shift",
        entity_id=shift.id,
        details={"shift_name": shift.shift_name, "warehouse_id": payload.warehouse_id},
    )
    db.commit()
    db.refresh(shift)
    return shift


def list_assignments(
    db: Session, *, organization_id: str, warehouse_id: str | None = None, shift_id: str | None = None
) -> list[WorkerShiftAssignment]:
    stmt = select(WorkerShiftAssignment).where(
        WorkerShiftAssignment.organization_id == organization_id
    )
    if warehouse_id:
        stmt = stmt.where(WorkerShiftAssignment.warehouse_id == warehouse_id)
    if shift_id:
        stmt = stmt.where(WorkerShiftAssignment.shift_id == shift_id)
    return db.scalars(stmt.order_by(WorkerShiftAssignment.created_at.desc())).all()


def assign_worker_to_shift(
    db: Session, *, organization_id: str, actor: User, payload: WorkerAssignmentCreate
) -> WorkerShiftAssignment:
    shift = db.scalar(
        select(WarehouseShift).where(
            WarehouseShift.id == payload.shift_id,
            WarehouseShift.organization_id == organization_id,
        )
    )
    if not shift:
        raise NotFoundError("Warehouse shift not found")
    if shift.status in {"completed", "cancelled"}:
        raise ValidationDomainError(f"Cannot assign workers to shift in status '{shift.status}'")

    worker = db.scalar(
        select(WarehouseWorker).where(
            WarehouseWorker.id == payload.worker_id,
            WarehouseWorker.organization_id == organization_id,
        )
    )
    if not worker or not worker.is_active:
        raise NotFoundError("Active warehouse worker not found")
    if worker.warehouse_id != shift.warehouse_id:
        raise ValidationDomainError("Worker belongs to a different warehouse than the target shift")

    task: WarehouseTask | None = None
    if payload.warehouse_task_id:
        task = db.scalar(
            select(WarehouseTask).where(
                WarehouseTask.id == payload.warehouse_task_id,
                WarehouseTask.organization_id == organization_id,
            )
        )
        if not task:
            raise NotFoundError("Warehouse task not found")
        if task.warehouse_id != shift.warehouse_id:
            raise ValidationDomainError("Warehouse task belongs to a different warehouse")
        if task.status == "completed":
            raise ValidationDomainError("Warehouse task is already completed")
        task.status = "in_progress"
        if worker.user_id:
            task.assigned_to_user_id = worker.user_id

    if shift.status == "scheduled":
        shift.status = "active"

    assignment = WorkerShiftAssignment(
        organization_id=organization_id,
        warehouse_id=shift.warehouse_id,
        shift_id=shift.id,
        worker_id=worker.id,
        warehouse_task_id=task.id if task else None,
        task_type=payload.task_type,
        status="in_progress" if task else "assigned",
        started_at=utc_now(),
        notes=payload.notes,
    )
    db.add(assignment)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="labor.assignment.created",
        entity_type="worker_shift_assignment",
        entity_id=assignment.id,
        details={"shift_id": shift.id, "worker_id": worker.id, "task_id": payload.warehouse_task_id},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def complete_worker_assignment(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    assignment_id: str,
    payload: WorkerAssignmentCompleteRequest,
) -> WorkerShiftAssignment:
    assignment = db.scalar(
        select(WorkerShiftAssignment).where(
            WorkerShiftAssignment.id == assignment_id,
            WorkerShiftAssignment.organization_id == organization_id,
        )
    )
    if not assignment:
        raise NotFoundError("Worker shift assignment not found")
    if assignment.status == "completed":
        raise ValidationDomainError("Assignment has already been completed")

    shift = db.scalar(
        select(WarehouseShift).where(
            WarehouseShift.id == assignment.shift_id,
            WarehouseShift.organization_id == organization_id,
        )
    )
    sla_target = shift.sla_target_minutes if shift else 45

    error_units = min(payload.error_units, payload.units_processed)
    accurate_units = (
        min(payload.accurate_units, payload.units_processed)
        if payload.accurate_units is not None
        else max(0, payload.units_processed - error_units)
    )

    now = utc_now()
    assignment.status = "completed"
    assignment.completed_at = now
    if payload.notes:
        assignment.notes = payload.notes

    if assignment.warehouse_task_id:
        task = db.scalar(
            select(WarehouseTask).where(
                WarehouseTask.id == assignment.warehouse_task_id,
                WarehouseTask.organization_id == organization_id,
            )
        )
        if task:
            task.status = "completed"

    rec = WorkerProductivityRecord(
        organization_id=organization_id,
        warehouse_id=assignment.warehouse_id,
        worker_id=assignment.worker_id,
        shift_id=assignment.shift_id,
        warehouse_task_id=assignment.warehouse_task_id,
        task_type=assignment.task_type,
        units_processed=payload.units_processed,
        accurate_units=accurate_units,
        error_units=error_units,
        completion_minutes=payload.completion_minutes,
        sla_target_minutes=sla_target,
        met_sla=payload.completion_minutes <= sla_target,
        recorded_at=now,
    )
    db.add(rec)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="labor.assignment.completed",
        entity_type="worker_shift_assignment",
        entity_id=assignment.id,
        details={"units_processed": payload.units_processed, "met_sla": rec.met_sla},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def list_productivity_records(
    db: Session, *, organization_id: str, warehouse_id: str | None = None
) -> list[WorkerProductivityRecord]:
    stmt = select(WorkerProductivityRecord).where(
        WorkerProductivityRecord.organization_id == organization_id
    )
    if warehouse_id:
        stmt = stmt.where(WorkerProductivityRecord.warehouse_id == warehouse_id)
    return db.scalars(stmt.order_by(WorkerProductivityRecord.recorded_at.desc()).limit(100)).all()


def get_labor_analytics(
    db: Session, *, organization_id: str, warehouse_id: str | None = None
) -> WarehouseLaborAnalyticsResponse:
    workers = list_workers(db, organization_id=organization_id, warehouse_id=warehouse_id)
    shifts = list_shifts(db, organization_id=organization_id, warehouse_id=warehouse_id)
    assignments = list_assignments(db, organization_id=organization_id, warehouse_id=warehouse_id)
    records = list_productivity_records(
        db, organization_id=organization_id, warehouse_id=warehouse_id
    )

    active_workers = [w for w in workers if w.is_active]
    planned_slots = sum(s.planned_headcount for s in shifts)
    assigned_distinct = len({(a.shift_id, a.worker_id) for a in assignments})
    shift_util_pct = (
        round(min(100.0, (assigned_distinct / planned_slots) * 100.0), 2)
        if planned_slots > 0
        else 0.0
    )

    def _accuracy_for(task_type_filter: str) -> float:
        sub = [r for r in records if r.task_type == task_type_filter]
        total_u = sum(r.units_processed for r in sub)
        acc_u = sum(r.accurate_units for r in sub)
        return round((acc_u / total_u) * 100.0, 2) if total_u > 0 else 100.0

    tasks_done = len(records)
    avg_mins = (
        round(sum(r.completion_minutes for r in records) / tasks_done, 2) if tasks_done > 0 else 0.0
    )
    sla_pct = (
        round((sum(1 for r in records if r.met_sla) / tasks_done) * 100.0, 2)
        if tasks_done > 0
        else 100.0
    )

    worker_indicators: list[WorkerProductivityIndicator] = []
    for w in workers:
        w_recs = [r for r in records if r.worker_id == w.id]
        cnt = len(w_recs)
        u_sum = sum(r.units_processed for r in w_recs)
        acc_sum = sum(r.accurate_units for r in w_recs)
        mins_sum = sum(r.completion_minutes for r in w_recs)
        worker_indicators.append(
            WorkerProductivityIndicator(
                worker_id=w.id,
                worker_code=w.worker_code,
                full_name=w.full_name,
                role_specialty=w.role_specialty,
                tasks_completed=cnt,
                total_units_processed=u_sum,
                avg_completion_minutes=round(mins_sum / cnt, 2) if cnt > 0 else 0.0,
                accuracy_pct=round((acc_sum / u_sum) * 100.0, 2) if u_sum > 0 else 100.0,
                sla_compliance_pct=(
                    round((sum(1 for r in w_recs if r.met_sla) / cnt) * 100.0, 2) if cnt > 0 else 100.0
                ),
                units_per_hour_indicator=(
                    round((u_sum / mins_sum) * 60.0, 2) if mins_sum > 0 else 0.0
                ),
            )
        )

    return WarehouseLaborAnalyticsResponse(
        total_active_workers=len(active_workers),
        total_shifts=len(shifts),
        tasks_completed=tasks_done,
        avg_completion_minutes=avg_mins,
        pick_accuracy_pct=_accuracy_for("picking"),
        pack_accuracy_pct=_accuracy_for("packing"),
        shift_utilization_pct=shift_util_pct,
        sla_compliance_pct=sla_pct,
        methodology_note=(
            "Operational warehouse throughput indicators derived from completed shift tasks and SLA logs; "
            "intended for staffing capacity planning rather than automated HR performance evaluations."
        ),
        workers=worker_indicators,
    )
