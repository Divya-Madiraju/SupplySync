"""Service layer for Delivery Scheduling, Driver Assignments, Rescheduling, Notifications & POD."""

from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.delivery import Delivery, DeliveryAssignment, DeliveryException, ProofOfDelivery
from app.models.fleet import Driver, Vehicle
from app.models.shipment import Shipment
from app.schemas.delivery import (
    DeliveryAssignRequest,
    DeliveryCreate,
    DeliveryExceptionCreate,
    DeliveryPerformanceSummary,
    DeliveryRescheduleRequest,
    DeliveryStatusUpdate,
    ProofOfDeliveryCreate,
)
from app.services.auth_service import record_audit_event


def _generate_delivery_number() -> str:
    return f"DLV-{utc_now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


def create_delivery(
    db: Session, *, organization_id: str, actor: User, payload: DeliveryCreate
) -> Delivery:
    num = (payload.delivery_number or _generate_delivery_number()).strip().upper()
    dup = db.execute(
        select(Delivery.id).where(
            Delivery.organization_id == organization_id,
            Delivery.delivery_number == num,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Delivery number already exists")

    if payload.shipment_id:
        shp = db.execute(
            select(Shipment.id).where(
                Shipment.organization_id == organization_id,
                Shipment.id == payload.shipment_id,
            )
        ).scalar_one_or_none()
        if shp is None:
            raise ValidationDomainError("Shipment not found in organization")

    dlv = Delivery(
        organization_id=organization_id,
        delivery_number=num,
        shipment_id=payload.shipment_id,
        route_id=payload.route_id,
        recipient_name=payload.recipient_name.strip(),
        recipient_phone=payload.recipient_phone,
        recipient_email=payload.recipient_email.lower() if payload.recipient_email else None,
        delivery_address=payload.delivery_address.strip(),
        city=payload.city,
        country=payload.country,
        scheduled_date=payload.scheduled_date,
        time_window_start=payload.time_window_start,
        time_window_end=payload.time_window_end,
        total_units=payload.total_units,
        notes=payload.notes,
    )
    db.add(dlv)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="delivery.scheduled",
        entity_type="delivery",
        entity_id=dlv.id,
        details={"delivery_number": num},
    )
    db.commit()
    return get_delivery(db, organization_id=organization_id, delivery_id=dlv.id)


def get_delivery(db: Session, *, organization_id: str, delivery_id: str) -> Delivery:
    dlv = db.execute(
        select(Delivery)
        .where(Delivery.organization_id == organization_id, Delivery.id == delivery_id)
        .options(selectinload(Delivery.assignments))
    ).scalar_one_or_none()
    if dlv is None:
        raise NotFoundError("Delivery not found")
    return dlv


def list_deliveries(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    status_filter: str | None = None,
    search: str | None = None,
) -> tuple[list[Delivery], PaginationMeta]:
    stmt = (
        select(Delivery)
        .where(Delivery.organization_id == organization_id)
        .options(selectinload(Delivery.assignments))
    )
    if status_filter:
        stmt = stmt.where(Delivery.status == status_filter)
    if search:
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(Delivery.delivery_number.ilike(pat), Delivery.recipient_name.ilike(pat))
        )
    stmt = stmt.order_by(Delivery.scheduled_date.desc(), Delivery.created_at.desc())
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta


def assign_delivery_driver(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    delivery_id: str,
    payload: DeliveryAssignRequest,
) -> Delivery:
    dlv = get_delivery(db, organization_id=organization_id, delivery_id=delivery_id)
    driver = db.execute(
        select(Driver).where(Driver.organization_id == organization_id, Driver.id == payload.driver_id)
    ).scalar_one_or_none()
    if driver is None:
        raise ValidationDomainError("Driver not found in organization")

    if payload.vehicle_id:
        veh = db.execute(
            select(Vehicle).where(Vehicle.organization_id == organization_id, Vehicle.id == payload.vehicle_id)
        ).scalar_one_or_none()
        if veh is None:
            raise ValidationDomainError("Vehicle not found in organization")

    for existing in dlv.assignments:
        if existing.status == "active":
            existing.status = "reassigned"

    assignment = DeliveryAssignment(
        organization_id=organization_id,
        delivery_id=dlv.id,
        driver_id=driver.id,
        vehicle_id=payload.vehicle_id,
        status="active",
        notes=payload.notes,
    )
    db.add(assignment)
    if dlv.status == "scheduled":
        dlv.status = "assigned"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="delivery.driver_assigned",
        entity_type="delivery",
        entity_id=dlv.id,
        details={"driver_id": driver.id},
    )
    db.commit()
    return get_delivery(db, organization_id=organization_id, delivery_id=dlv.id)


def update_delivery_status(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    delivery_id: str,
    payload: DeliveryStatusUpdate,
) -> Delivery:
    dlv = get_delivery(db, organization_id=organization_id, delivery_id=delivery_id)
    if payload.delivered_units is not None:
        if payload.delivered_units > dlv.total_units:
            raise ValidationDomainError("delivered_units cannot exceed total_units")
        dlv.delivered_units = payload.delivered_units
        if 0 < payload.delivered_units < dlv.total_units and payload.status == "delivered":
            dlv.status = "partially_delivered"
        else:
            dlv.status = payload.status
    else:
        dlv.status = payload.status
        if payload.status == "delivered":
            dlv.delivered_units = dlv.total_units

    if payload.notes is not None:
        dlv.notes = payload.notes

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="delivery.status_updated",
        entity_type="delivery",
        entity_id=dlv.id,
        details={"status": dlv.status, "delivered_units": dlv.delivered_units},
    )
    db.commit()
    return get_delivery(db, organization_id=organization_id, delivery_id=dlv.id)


def reschedule_delivery(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    delivery_id: str,
    payload: DeliveryRescheduleRequest,
) -> Delivery:
    dlv = get_delivery(db, organization_id=organization_id, delivery_id=delivery_id)
    dlv.rescheduled_date = payload.new_date
    dlv.scheduled_date = payload.new_date
    if payload.time_window_start:
        dlv.time_window_start = payload.time_window_start
    if payload.time_window_end:
        dlv.time_window_end = payload.time_window_end
    dlv.status = "rescheduled"
    if payload.reason:
        dlv.notes = payload.reason

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="delivery.rescheduled",
        entity_type="delivery",
        entity_id=dlv.id,
        details={"new_date": payload.new_date.isoformat()},
    )
    db.commit()
    return get_delivery(db, organization_id=organization_id, delivery_id=dlv.id)


def notify_customer_delivery(
    db: Session, *, organization_id: str, actor: User, delivery_id: str
) -> Delivery:
    dlv = get_delivery(db, organization_id=organization_id, delivery_id=delivery_id)
    dlv.customer_notified_at = utc_now()
    dlv.notification_status = f"notified_{dlv.status}"
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="delivery.customer_notified",
        entity_type="delivery",
        entity_id=dlv.id,
    )
    db.commit()
    return get_delivery(db, organization_id=organization_id, delivery_id=dlv.id)


def record_proof_of_delivery(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    delivery_id: str,
    payload: ProofOfDeliveryCreate,
) -> ProofOfDelivery:
    dlv = get_delivery(db, organization_id=organization_id, delivery_id=delivery_id)
    existing = db.execute(
        select(ProofOfDelivery.id).where(ProofOfDelivery.delivery_id == dlv.id)
    ).scalar_one_or_none()
    if existing:
        raise ConflictError("Proof of delivery already recorded for this delivery")

    units = payload.delivered_units if payload.delivered_units is not None else dlv.total_units
    if units > dlv.total_units:
        raise ValidationDomainError("delivered_units cannot exceed total_units")

    now = utc_now()
    pod = ProofOfDelivery(
        organization_id=organization_id,
        delivery_id=dlv.id,
        signed_by_name=payload.signed_by_name.strip(),
        signature_data=payload.signature_data,
        photo_url=payload.photo_url,
        delivered_at=now,
        latitude=payload.latitude,
        longitude=payload.longitude,
        is_simulated_gps=payload.is_simulated_gps,
        condition_status=payload.condition_status,
        notes=payload.notes,
        recorded_by_user_id=actor.id,
    )
    db.add(pod)

    dlv.delivered_units = units
    dlv.status = "partially_delivered" if units < dlv.total_units else "delivered"

    if dlv.shipment_id and dlv.status == "delivered":
        shp = db.execute(
            select(Shipment).where(
                Shipment.organization_id == organization_id,
                Shipment.id == dlv.shipment_id,
            )
        ).scalar_one_or_none()
        if shp and shp.status not in {"delivered", "cancelled"}:
            shp.status = "delivered"
            shp.actual_delivery_at = now

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="delivery.pod_recorded",
        entity_type="proof_of_delivery",
        entity_id=dlv.id,
        details={"signed_by": pod.signed_by_name, "condition": pod.condition_status},
    )
    db.commit()
    db.refresh(pod)
    return pod


def get_proof_of_delivery(
    db: Session, *, organization_id: str, delivery_id: str
) -> ProofOfDelivery:
    get_delivery(db, organization_id=organization_id, delivery_id=delivery_id)
    pod = db.execute(
        select(ProofOfDelivery).where(
            ProofOfDelivery.organization_id == organization_id,
            ProofOfDelivery.delivery_id == delivery_id,
        )
    ).scalar_one_or_none()
    if pod is None:
        raise NotFoundError("Proof of delivery not found")
    return pod


def report_delivery_exception(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    delivery_id: str,
    payload: DeliveryExceptionCreate,
) -> DeliveryException:
    dlv = get_delivery(db, organization_id=organization_id, delivery_id=delivery_id)
    auto_resched = payload.reschedule_date is not None
    exc = DeliveryException(
        organization_id=organization_id,
        delivery_id=dlv.id,
        exception_type=payload.exception_type,
        severity=payload.severity,
        status="open",
        auto_rescheduled=auto_resched,
        description=payload.description.strip(),
        reported_by_user_id=actor.id,
    )
    db.add(exc)

    if auto_resched and payload.reschedule_date is not None:
        dlv.rescheduled_date = payload.reschedule_date
        dlv.scheduled_date = payload.reschedule_date
        dlv.status = "rescheduled"
    else:
        dlv.status = "failed"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="delivery.exception_reported",
        entity_type="delivery_exception",
        entity_id=exc.id,
        details={"type": exc.exception_type, "auto_rescheduled": auto_resched},
    )
    db.commit()
    db.refresh(exc)
    return exc


def list_delivery_exceptions(
    db: Session, *, organization_id: str, delivery_id: str
) -> list[DeliveryException]:
    get_delivery(db, organization_id=organization_id, delivery_id=delivery_id)
    return list(
        db.execute(
            select(DeliveryException)
            .where(
                DeliveryException.organization_id == organization_id,
                DeliveryException.delivery_id == delivery_id,
            )
            .order_by(DeliveryException.reported_at.desc())
        )
        .scalars()
        .all()
    )


def resolve_delivery_exception(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    exception_id: str,
    resolution_notes: str,
) -> DeliveryException:
    exc = db.execute(
        select(DeliveryException).where(
            DeliveryException.organization_id == organization_id,
            DeliveryException.id == exception_id,
        )
    ).scalar_one_or_none()
    if exc is None:
        raise NotFoundError("Delivery exception not found")

    exc.status = "resolved"
    exc.resolved_at = utc_now()
    exc.resolution_notes = resolution_notes.strip()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="delivery.exception_resolved",
        entity_type="delivery_exception",
        entity_id=exc.id,
    )
    db.commit()
    db.refresh(exc)
    return exc


def get_delivery_performance_summary(
    db: Session, *, organization_id: str
) -> DeliveryPerformanceSummary:
    deliveries = list(
        db.execute(select(Delivery).where(Delivery.organization_id == organization_id))
        .scalars()
        .all()
    )
    open_exc = list(
        db.execute(
            select(DeliveryException.id).where(
                DeliveryException.organization_id == organization_id,
                DeliveryException.status == "open",
            )
        )
        .scalars()
        .all()
    )
    total = len(deliveries)
    delivered = sum(1 for d in deliveries if d.status == "delivered")
    return DeliveryPerformanceSummary(
        total_deliveries=total,
        delivered_count=delivered,
        partially_delivered_count=sum(1 for d in deliveries if d.status == "partially_delivered"),
        failed_count=sum(1 for d in deliveries if d.status == "failed"),
        rescheduled_count=sum(1 for d in deliveries if d.status == "rescheduled"),
        open_exceptions=len(open_exc),
        completion_rate_pct=round((delivered / total) * 100, 2) if total else 0.0,
    )
