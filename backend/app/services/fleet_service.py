"""Service layer for Fleet Vehicles, Maintenance Schedules, Fuel Logs, and Costs."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.core.security import get_user_permission_codes
from app.models.auth import User
from app.models.fleet import (
    Driver,
    DriverDocument,
    FleetAssignment,
    FuelRecord,
    Vehicle,
    VehicleMaintenanceRecord,
    VehicleType,
)
from app.models.shipment import Shipment
from app.schemas.fleet import (
    DriverComplianceAlert,
    DriverCreate,
    DriverDocumentCreate,
    DriverResponse,
    DriverUpdate,
    FleetAssignmentCreate,
    FleetUtilizationSummary,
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


def _mask_string(val: str | None) -> str | None:
    if not val:
        return val
    if len(val) <= 4:
        return "****"
    return f"{'*' * (len(val) - 4)}{val[-4:]}"


def serialize_driver_for_user(driver: Driver, viewer: User) -> DriverResponse:
    """Apply RBAC PII redaction when viewer lacks drivers:pii_read."""
    can_view_pii = viewer.is_org_admin or ("drivers:pii_read" in get_user_permission_codes(viewer))
    resp = DriverResponse.model_validate(driver)
    if not can_view_pii:
        resp.phone = _mask_string(resp.phone)
        resp.email = "***@redacted" if resp.email else None
        resp.license_number = _mask_string(resp.license_number) or "****"
        resp.pii_redacted = True
        for doc in resp.documents:
            doc.document_number = _mask_string(doc.document_number) or "****"
    return resp


def create_driver(
    db: Session, *, organization_id: str, actor: User, payload: DriverCreate
) -> DriverResponse:
    code = payload.employee_code.strip().upper()
    dup = db.execute(
        select(Driver.id).where(Driver.organization_id == organization_id, Driver.employee_code == code)
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Driver employee_code already exists", details={"employee_code": code})

    driver = Driver(
        organization_id=organization_id,
        transporter_id=payload.transporter_id,
        employee_code=code,
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        email=payload.email.lower() if payload.email else None,
        license_number=payload.license_number.strip().upper(),
        license_class=payload.license_class.strip().upper(),
        license_expiry_date=payload.license_expiry_date,
        notes=payload.notes,
    )
    db.add(driver)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.driver_created",
        entity_type="driver",
        entity_id=driver.id,
        details={"employee_code": code},
    )
    db.commit()
    db.refresh(driver)
    return serialize_driver_for_user(driver, actor)


def get_driver_orm(db: Session, *, organization_id: str, driver_id: str) -> Driver:
    d = db.execute(
        select(Driver)
        .where(Driver.organization_id == organization_id, Driver.id == driver_id)
        .options(selectinload(Driver.documents))
    ).scalar_one_or_none()
    if d is None:
        raise NotFoundError("Driver not found")
    return d


def list_drivers(
    db: Session,
    *,
    organization_id: str,
    viewer: User,
    pagination: PaginationParams,
    availability_status: str | None = None,
) -> tuple[list[DriverResponse], PaginationMeta]:
    stmt = (
        select(Driver)
        .where(Driver.organization_id == organization_id)
        .options(selectinload(Driver.documents))
    )
    if availability_status:
        stmt = stmt.where(Driver.availability_status == availability_status)
    stmt = stmt.order_by(Driver.full_name.asc())
    rows, meta = paginate_select(db, stmt, pagination)
    return [serialize_driver_for_user(d, viewer) for d in rows], meta


def update_driver(
    db: Session, *, organization_id: str, actor: User, driver_id: str, payload: DriverUpdate
) -> DriverResponse:
    d = get_driver_orm(db, organization_id=organization_id, driver_id=driver_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(d, field, value)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.driver_updated",
        entity_type="driver",
        entity_id=d.id,
    )
    db.commit()
    db.refresh(d)
    return serialize_driver_for_user(d, actor)


def add_driver_document(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    driver_id: str,
    payload: DriverDocumentCreate,
) -> DriverDocument:
    d = get_driver_orm(db, organization_id=organization_id, driver_id=driver_id)
    doc = DriverDocument(
        organization_id=organization_id,
        driver_id=d.id,
        document_type=payload.document_type,
        document_number=payload.document_number.strip().upper(),
        issued_date=payload.issued_date,
        expiry_date=payload.expiry_date,
    )
    db.add(doc)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.driver_document_added",
        entity_type="driver_document",
        entity_id=doc.id,
    )
    db.commit()
    db.refresh(doc)
    return doc


def list_driver_compliance_alerts(
    db: Session, *, organization_id: str, days_ahead: int = 30
) -> list[DriverComplianceAlert]:
    today = date.today()
    cutoff = today + timedelta(days=days_ahead)
    drivers = (
        db.execute(
            select(Driver)
            .where(Driver.organization_id == organization_id, Driver.is_active.is_(True))
            .options(selectinload(Driver.documents))
        )
        .scalars()
        .all()
    )
    alerts: list[DriverComplianceAlert] = []
    for d in drivers:
        if d.license_expiry_date <= cutoff:
            alerts.append(
                DriverComplianceAlert(
                    driver_id=d.id,
                    employee_code=d.employee_code,
                    full_name=d.full_name,
                    alert_type=f"license_{d.license_class}",
                    expiry_date=d.license_expiry_date,
                    days_remaining=(d.license_expiry_date - today).days,
                )
            )
        for doc in d.documents:
            if doc.expiry_date and doc.expiry_date <= cutoff:
                alerts.append(
                    DriverComplianceAlert(
                        driver_id=d.id,
                        employee_code=d.employee_code,
                        full_name=d.full_name,
                        alert_type=f"document_{doc.document_type}",
                        expiry_date=doc.expiry_date,
                        days_remaining=(doc.expiry_date - today).days,
                    )
                )
    return sorted(alerts, key=lambda a: a.days_remaining)


def create_fleet_assignment(
    db: Session, *, organization_id: str, actor: User, payload: FleetAssignmentCreate
) -> FleetAssignment:
    vehicle = get_vehicle(db, organization_id=organization_id, vehicle_id=payload.vehicle_id)
    if vehicle.status != "available":
        raise ValidationDomainError(f"Vehicle is not available (current status: '{vehicle.status}')")

    driver = get_driver_orm(db, organization_id=organization_id, driver_id=payload.driver_id)
    if driver.availability_status != "available":
        raise ValidationDomainError(
            f"Driver is not available (current status: '{driver.availability_status}')"
        )

    if payload.shipment_id:
        shp = db.execute(
            select(Shipment.id).where(
                Shipment.organization_id == organization_id,
                Shipment.id == payload.shipment_id,
            )
        ).scalar_one_or_none()
        if shp is None:
            raise ValidationDomainError("Shipment not found in organization")

    assignment = FleetAssignment(
        organization_id=organization_id,
        vehicle_id=vehicle.id,
        driver_id=driver.id,
        shipment_id=payload.shipment_id,
        expected_return_at=payload.expected_return_at,
        status="active",
        notes=payload.notes,
    )
    vehicle.status = "assigned"
    driver.availability_status = "on_duty"
    db.add(assignment)
    db.flush()

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.assignment_created",
        entity_type="fleet_assignment",
        entity_id=assignment.id,
        details={"vehicle_id": vehicle.id, "driver_id": driver.id},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def complete_fleet_assignment(
    db: Session, *, organization_id: str, actor: User, assignment_id: str
) -> FleetAssignment:
    assignment = db.execute(
        select(FleetAssignment).where(
            FleetAssignment.organization_id == organization_id,
            FleetAssignment.id == assignment_id,
        )
    ).scalar_one_or_none()
    if assignment is None:
        raise NotFoundError("Fleet assignment not found")
    if assignment.status != "active":
        raise ValidationDomainError(f"Assignment is already '{assignment.status}'")

    assignment.status = "completed"
    assignment.released_at = utc_now()
    vehicle = get_vehicle(db, organization_id=organization_id, vehicle_id=assignment.vehicle_id)
    driver = get_driver_orm(db, organization_id=organization_id, driver_id=assignment.driver_id)
    if vehicle.status == "assigned":
        vehicle.status = "available"
    if driver.availability_status == "on_duty":
        driver.availability_status = "available"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="fleet.assignment_completed",
        entity_type="fleet_assignment",
        entity_id=assignment.id,
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def get_fleet_utilization(db: Session, *, organization_id: str) -> FleetUtilizationSummary:
    vehicles = list(
        db.execute(select(Vehicle).where(Vehicle.organization_id == organization_id, Vehicle.is_active.is_(True)))
        .scalars()
        .all()
    )
    drivers = list(
        db.execute(select(Driver).where(Driver.organization_id == organization_id, Driver.is_active.is_(True)))
        .scalars()
        .all()
    )
    active_assignments = list(
        db.execute(
            select(FleetAssignment.id).where(
                FleetAssignment.organization_id == organization_id,
                FleetAssignment.status == "active",
            )
        )
        .scalars()
        .all()
    )
    total_v = len(vehicles)
    assigned_v = sum(1 for v in vehicles if v.status == "assigned")
    return FleetUtilizationSummary(
        total_vehicles=total_v,
        available_vehicles=sum(1 for v in vehicles if v.status == "available"),
        assigned_vehicles=assigned_v,
        maintenance_vehicles=sum(1 for v in vehicles if v.status == "maintenance"),
        utilization_pct=round((assigned_v / total_v) * 100, 2) if total_v else 0.0,
        total_drivers=len(drivers),
        available_drivers=sum(1 for d in drivers if d.availability_status == "available"),
        on_duty_drivers=sum(1 for d in drivers if d.availability_status == "on_duty"),
        active_assignments=len(active_assignments),
    )
