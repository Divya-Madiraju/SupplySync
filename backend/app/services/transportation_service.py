"""Service layer for Transporters and Transport Contracts."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.shipment import Shipment
from app.models.transportation import TransportContract, Transporter
from app.schemas.transportation import (
    TransportContractCreate,
    TransporterCreate,
    TransporterPerformanceReport,
    TransporterUpdate,
)
from app.services.auth_service import record_audit_event


def create_transporter(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: TransporterCreate,
) -> Transporter:
    code = payload.code.strip().upper()
    exists = db.execute(
        select(Transporter.id).where(
            Transporter.organization_id == organization_id,
            Transporter.code == code,
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Transporter code already exists", details={"code": code})

    transporter = Transporter(
        organization_id=organization_id,
        code=code,
        name=payload.name.strip(),
        service_modes=payload.service_modes.lower().strip(),
        country=payload.country.strip(),
        city=payload.city,
        contact_email=payload.contact_email.lower() if payload.contact_email else None,
        contact_phone=payload.contact_phone,
        base_rate_per_km=payload.base_rate_per_km,
        currency=payload.currency.upper(),
        notes=payload.notes,
    )
    db.add(transporter)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="transporter.created",
        entity_type="transporter",
        entity_id=transporter.id,
        details={"code": code},
    )
    db.commit()
    return get_transporter(db, organization_id=organization_id, transporter_id=transporter.id)


def get_transporter(db: Session, *, organization_id: str, transporter_id: str) -> Transporter:
    t = db.execute(
        select(Transporter)
        .where(Transporter.organization_id == organization_id, Transporter.id == transporter_id)
        .options(selectinload(Transporter.contracts))
    ).scalar_one_or_none()
    if t is None:
        raise NotFoundError("Transporter not found")
    return t


def list_transporters(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    search: str | None = None,
) -> tuple[list[Transporter], PaginationMeta]:
    stmt = (
        select(Transporter)
        .where(Transporter.organization_id == organization_id)
        .options(selectinload(Transporter.contracts))
    )
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Transporter.code.ilike(pattern), Transporter.name.ilike(pattern)))
    stmt = stmt.order_by(Transporter.name.asc())
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta


def update_transporter(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    transporter_id: str,
    payload: TransporterUpdate,
) -> Transporter:
    t = get_transporter(db, organization_id=organization_id, transporter_id=transporter_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(t, field, value)
    if payload.status == "inactive":
        t.is_active = False
    elif payload.status == "active":
        t.is_active = True

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="transporter.updated",
        entity_type="transporter",
        entity_id=t.id,
    )
    db.commit()
    return get_transporter(db, organization_id=organization_id, transporter_id=t.id)


def create_transport_contract(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    transporter_id: str,
    payload: TransportContractCreate,
) -> TransportContract:
    t = get_transporter(db, organization_id=organization_id, transporter_id=transporter_id)
    if payload.end_date < payload.start_date:
        raise ValidationDomainError("Contract end_date must be on or after start_date")

    num = payload.contract_number.strip().upper()
    dup = db.execute(
        select(TransportContract.id).where(
            TransportContract.organization_id == organization_id,
            TransportContract.contract_number == num,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Transport contract number already exists")

    contract = TransportContract(
        organization_id=organization_id,
        transporter_id=t.id,
        contract_number=num,
        title=payload.title.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        committed_capacity_shipments=payload.committed_capacity_shipments,
        rate_per_km=payload.rate_per_km,
        currency=payload.currency.upper(),
        sla_on_time_target_pct=payload.sla_on_time_target_pct,
        terms_summary=payload.terms_summary,
    )
    db.add(contract)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="transporter.contract_created",
        entity_type="transport_contract",
        entity_id=contract.id,
    )
    db.commit()
    db.refresh(contract)
    return contract


def get_transporter_performance_report(
    db: Session, *, organization_id: str, transporter_id: str
) -> TransporterPerformanceReport:
    t = get_transporter(db, organization_id=organization_id, transporter_id=transporter_id)
    shipments = list(
        db.execute(
            select(Shipment).where(
                Shipment.organization_id == organization_id,
                Shipment.carrier_name == t.name,
            )
        )
        .scalars()
        .all()
    )
    delivered = sum(1 for s in shipments if s.status == "delivered")
    delayed = sum(1 for s in shipments if s.status == "delayed")
    total = len(shipments)
    if total > 0:
        otd = (Decimal(total - delayed) / Decimal(total) * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        otd = t.on_time_pct

    return TransporterPerformanceReport(
        transporter_id=t.id,
        code=t.code,
        name=t.name,
        active_contracts=sum(1 for c in t.contracts if c.status == "active"),
        matched_shipments=total,
        delivered_shipments=delivered,
        delayed_shipments=delayed,
        calculated_on_time_pct=otd,
        base_rate_per_km=t.base_rate_per_km,
        currency=t.currency,
    )
