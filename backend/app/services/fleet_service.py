"""Service layer for Fleet Vehicles, Maintenance Schedules, Fuel Logs, and Costs."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.fleet import FuelRecord, Vehicle, VehicleMaintenanceRecord, VehicleType
from app.schemas.fleet import (
    FuelRecordCreate,
    MaintenanceCreate,
    VehicleCreate,
    VehicleOperatingCostSummary,
    VehicleTypeCreate,
    VehicleUpdate,
)
from app.services.auth_service import record_audit_event


def create_vehicle_type(
    db: Session, *, organization_id: str, actor: User, payload: VehicleTypeCreate
) -> VehicleType:
    code = payload.code.strip().upper()
    dup = db.execute(
        select(VehicleType.id).where(
            VehicleType.organization_id == organization_id,
            VehicleType.code == code,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Vehicle type code already exists")

    vt = VehicleType(
        organization_id=organization_id,
        code=code,
        name=payload.name.strip(),
        max_payload_kg=payload.max_payload_kg,
        max_volume_cbm=payload.max_volume_cbm,
        fuel_type=payload.fuel_type,
        refrigerated=payload.refrigerated,
    )
    db.add(vt)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.vehicle_type_created",
        entity_type="vehicle_type",
        entity_id=vt.id,
    )
    db.commit()
    db.refresh(vt)
    return vt


def list_vehicle_types(db: Session, *, organization_id: str) -> list[VehicleType]:
    return list(
        db.execute(
            select(VehicleType)
            .where(VehicleType.organization_id == organization_id)
            .order_by(VehicleType.name.asc())
        )
        .scalars()
        .all()
    )


def create_vehicle(
    db: Session, *, organization_id: str, actor: User, payload: VehicleCreate
) -> Vehicle:
    reg = payload.registration_number.strip().upper()
    dup = db.execute(
        select(Vehicle.id).where(
            Vehicle.organization_id == organization_id,
            Vehicle.registration_number == reg,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Vehicle registration number already exists", details={"registration_number": reg})

    vehicle = Vehicle(
        organization_id=organization_id,
        vehicle_type_id=payload.vehicle_type_id,
        transporter_id=payload.transporter_id,
        home_warehouse_id=payload.home_warehouse_id,
        registration_number=reg,
        vin=payload.vin,
        make=payload.make.strip(),
        model=payload.model.strip(),
        year=payload.year,
        capacity_weight_kg=payload.capacity_weight_kg,
        capacity_volume_cbm=payload.capacity_volume_cbm,
        odometer_km=payload.odometer_km,
        notes=payload.notes,
    )
    db.add(vehicle)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.vehicle_created",
        entity_type="vehicle",
        entity_id=vehicle.id,
        details={"registration_number": reg},
    )
    db.commit()
    db.refresh(vehicle)
    return vehicle


def get_vehicle(db: Session, *, organization_id: str, vehicle_id: str) -> Vehicle:
    v = db.execute(
        select(Vehicle).where(Vehicle.organization_id == organization_id, Vehicle.id == vehicle_id)
    ).scalar_one_or_none()
    if v is None:
        raise NotFoundError("Vehicle not found")
    return v


def list_vehicles(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    status_filter: str | None = None,
) -> tuple[list[Vehicle], PaginationMeta]:
    stmt = select(Vehicle).where(Vehicle.organization_id == organization_id)
    if status_filter:
        stmt = stmt.where(Vehicle.status == status_filter)
    stmt = stmt.order_by(Vehicle.registration_number.asc())
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta


def update_vehicle(
    db: Session, *, organization_id: str, actor: User, vehicle_id: str, payload: VehicleUpdate
) -> Vehicle:
    v = get_vehicle(db, organization_id=organization_id, vehicle_id=vehicle_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(v, field, value)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.vehicle_updated",
        entity_type="vehicle",
        entity_id=v.id,
    )
    db.commit()
    db.refresh(v)
    return v


def add_maintenance_record(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    vehicle_id: str,
    payload: MaintenanceCreate,
) -> VehicleMaintenanceRecord:
    v = get_vehicle(db, organization_id=organization_id, vehicle_id=vehicle_id)
    rec = VehicleMaintenanceRecord(
        organization_id=organization_id,
        vehicle_id=v.id,
        maintenance_type=payload.maintenance_type,
        service_date=payload.service_date,
        next_service_date=payload.next_service_date,
        odometer_km=payload.odometer_km,
        cost=payload.cost,
        currency=payload.currency.upper(),
        vendor_name=payload.vendor_name,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(rec)
    if payload.status == "in_progress":
        v.status = "maintenance"
    elif payload.status == "completed" and v.status == "maintenance":
        v.status = "available"
    if payload.odometer_km > v.odometer_km:
        v.odometer_km = payload.odometer_km

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.maintenance_recorded",
        entity_type="vehicle_maintenance",
        entity_id=rec.id,
    )
    db.commit()
    db.refresh(rec)
    return rec


def add_fuel_record(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    vehicle_id: str,
    payload: FuelRecordCreate,
) -> FuelRecord:
    v = get_vehicle(db, organization_id=organization_id, vehicle_id=vehicle_id)
    if payload.odometer_km < v.odometer_km:
        raise ValidationDomainError("Fuel odometer reading cannot be lower than current vehicle odometer")

    distance = payload.odometer_km - v.odometer_km
    efficiency = None
    if distance > 0:
        efficiency = (Decimal(distance) / payload.liters).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        v.odometer_km = payload.odometer_km

    rec = FuelRecord(
        organization_id=organization_id,
        vehicle_id=v.id,
        fuel_date=payload.fuel_date,
        liters=payload.liters,
        total_cost=payload.total_cost,
        currency=payload.currency.upper(),
        odometer_km=payload.odometer_km,
        station_name=payload.station_name,
        efficiency_km_per_liter=efficiency,
    )
    db.add(rec)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.fuel_recorded",
        entity_type="fuel_record",
        entity_id=rec.id,
    )
    db.commit()
    db.refresh(rec)
    return rec


def get_vehicle_operating_costs(
    db: Session, *, organization_id: str, vehicle_id: str
) -> VehicleOperatingCostSummary:
    v = get_vehicle(db, organization_id=organization_id, vehicle_id=vehicle_id)
    maint = list(
        db.execute(
            select(VehicleMaintenanceRecord).where(
                VehicleMaintenanceRecord.organization_id == organization_id,
                VehicleMaintenanceRecord.vehicle_id == v.id,
            )
        )
        .scalars()
        .all()
    )
    fuel = list(
        db.execute(
            select(FuelRecord).where(
                FuelRecord.organization_id == organization_id,
                FuelRecord.vehicle_id == v.id,
            )
        )
        .scalars()
        .all()
    )
    m_cost = sum((m.cost for m in maint), Decimal("0.00"))
    f_cost = sum((f.total_cost for f in fuel), Decimal("0.00"))
    f_liters = sum((f.liters for f in fuel), Decimal("0.00"))
    return VehicleOperatingCostSummary(
        vehicle_id=v.id,
        registration_number=v.registration_number,
        total_maintenance_cost=m_cost,
        total_fuel_cost=f_cost,
        total_operating_cost=(m_cost + f_cost).quantize(Decimal("0.01")),
        total_fuel_liters=f_liters,
        maintenance_count=len(maint),
        fuel_fill_count=len(fuel),
    )
