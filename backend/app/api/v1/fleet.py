"""Fleet Management REST API routes (vehicle types, vehicles, maintenance, fuel)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.models.fleet import FleetAssignment, FuelRecord, VehicleMaintenanceRecord
from app.schemas.fleet import (
    DriverComplianceAlert,
    DriverCreate,
    DriverDocumentCreate,
    DriverDocumentResponse,
    DriverResponse,
    DriverUpdate,
    FleetAssignmentCreate,
    FleetAssignmentResponse,
    FleetUtilizationSummary,
    FuelRecordCreate,
    FuelRecordResponse,
    MaintenanceCreate,
    MaintenanceResponse,
    VehicleCreate,
    VehicleOperatingCostSummary,
    VehicleResponse,
    VehicleTypeCreate,
    VehicleTypeResponse,
    VehicleUpdate,
)
from app.services.fleet_service import (
    add_driver_document,
    add_fuel_record,
    add_maintenance_record,
    complete_fleet_assignment,
    create_driver,
    create_fleet_assignment,
    create_vehicle,
    create_vehicle_type,
    get_driver_orm,
    get_fleet_utilization,
    get_vehicle,
    get_vehicle_operating_costs,
    list_driver_compliance_alerts,
    list_drivers,
    list_vehicle_types,
    list_vehicles,
    serialize_driver_for_user,
    update_driver,
    update_vehicle,
)

router = APIRouter(prefix="/fleet")


@router.get("/vehicle-types", response_model=list[VehicleTypeResponse])
def get_vehicle_types(
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> list[VehicleTypeResponse]:
    return [
        VehicleTypeResponse.model_validate(vt)
        for vt in list_vehicle_types(db, organization_id=current_user.organization_id)
    ]


@router.post("/vehicle-types", response_model=VehicleTypeResponse, status_code=status.HTTP_201_CREATED)
def post_vehicle_type(
    payload: VehicleTypeCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> VehicleTypeResponse:
    return create_vehicle_type(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/vehicles", response_model=PaginatedResponse[VehicleResponse])
def get_vehicles(
    status_filter: str | None = Query(default=None, alias="status"),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[VehicleResponse]:
    rows, meta = list_vehicles(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        status_filter=status_filter,
    )
    return PaginatedResponse[VehicleResponse](
        items=[VehicleResponse.model_validate(v) for v in rows],
        meta=meta,
    )


@router.post("/vehicles", response_model=VehicleResponse, status_code=status.HTTP_201_CREATED)
def post_vehicle(
    payload: VehicleCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> VehicleResponse:
    return create_vehicle(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/vehicles/{vehicle_id}", response_model=VehicleResponse)
def get_vehicle_detail(
    vehicle_id: str,
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> VehicleResponse:
    return get_vehicle(db, organization_id=current_user.organization_id, vehicle_id=vehicle_id)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleResponse)
def patch_vehicle(
    vehicle_id: str,
    payload: VehicleUpdate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> VehicleResponse:
    return update_vehicle(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        vehicle_id=vehicle_id,
        payload=payload,
    )


@router.get("/vehicles/{vehicle_id}/maintenance", response_model=list[MaintenanceResponse])
def get_vehicle_maintenance(
    vehicle_id: str,
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> list[MaintenanceResponse]:
    get_vehicle(db, organization_id=current_user.organization_id, vehicle_id=vehicle_id)
    rows = (
        db.execute(
            select(VehicleMaintenanceRecord)
            .where(
                VehicleMaintenanceRecord.organization_id == current_user.organization_id,
                VehicleMaintenanceRecord.vehicle_id == vehicle_id,
            )
            .order_by(VehicleMaintenanceRecord.service_date.desc())
        )
        .scalars()
        .all()
    )
    return [MaintenanceResponse.model_validate(m) for m in rows]


@router.post("/vehicles/{vehicle_id}/maintenance", response_model=MaintenanceResponse, status_code=status.HTTP_201_CREATED)
def post_vehicle_maintenance(
    vehicle_id: str,
    payload: MaintenanceCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> MaintenanceResponse:
    return add_maintenance_record(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        vehicle_id=vehicle_id,
        payload=payload,
    )


@router.get("/vehicles/{vehicle_id}/fuel", response_model=list[FuelRecordResponse])
def get_vehicle_fuel(
    vehicle_id: str,
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> list[FuelRecordResponse]:
    get_vehicle(db, organization_id=current_user.organization_id, vehicle_id=vehicle_id)
    rows = (
        db.execute(
            select(FuelRecord)
            .where(
                FuelRecord.organization_id == current_user.organization_id,
                FuelRecord.vehicle_id == vehicle_id,
            )
            .order_by(FuelRecord.fuel_date.desc())
        )
        .scalars()
        .all()
    )
    return [FuelRecordResponse.model_validate(f) for f in rows]


@router.post("/vehicles/{vehicle_id}/fuel", response_model=FuelRecordResponse, status_code=status.HTTP_201_CREATED)
def post_vehicle_fuel(
    vehicle_id: str,
    payload: FuelRecordCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> FuelRecordResponse:
    return add_fuel_record(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        vehicle_id=vehicle_id,
        payload=payload,
    )


@router.get("/vehicles/{vehicle_id}/costs", response_model=VehicleOperatingCostSummary)
def get_vehicle_costs(
    vehicle_id: str,
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> VehicleOperatingCostSummary:
    return get_vehicle_operating_costs(
        db, organization_id=current_user.organization_id, vehicle_id=vehicle_id
    )


@router.get("/drivers/compliance-alerts", response_model=list[DriverComplianceAlert])
def get_driver_compliance_alerts(
    days_ahead: int = Query(default=30, ge=1, le=365),
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> list[DriverComplianceAlert]:
    return list_driver_compliance_alerts(
        db, organization_id=current_user.organization_id, days_ahead=days_ahead
    )


@router.get("/drivers", response_model=PaginatedResponse[DriverResponse])
def get_drivers(
    availability_status: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DriverResponse]:
    rows, meta = list_drivers(
        db,
        organization_id=current_user.organization_id,
        viewer=current_user,
        pagination=pagination,
        availability_status=availability_status,
    )
    return PaginatedResponse[DriverResponse](items=rows, meta=meta)


@router.post("/drivers", response_model=DriverResponse, status_code=status.HTTP_201_CREATED)
def post_driver(
    payload: DriverCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> DriverResponse:
    return create_driver(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/drivers/{driver_id}", response_model=DriverResponse)
def get_driver_detail(
    driver_id: str,
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> DriverResponse:
    d = get_driver_orm(db, organization_id=current_user.organization_id, driver_id=driver_id)
    return serialize_driver_for_user(d, current_user)


@router.patch("/drivers/{driver_id}", response_model=DriverResponse)
def patch_driver(
    driver_id: str,
    payload: DriverUpdate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> DriverResponse:
    return update_driver(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        driver_id=driver_id,
        payload=payload,
    )


@router.post("/drivers/{driver_id}/documents", response_model=DriverDocumentResponse, status_code=status.HTTP_201_CREATED)
def post_driver_document(
    driver_id: str,
    payload: DriverDocumentCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> DriverDocumentResponse:
    return add_driver_document(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        driver_id=driver_id,
        payload=payload,
    )


@router.get("/utilization", response_model=FleetUtilizationSummary)
def get_utilization(
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> FleetUtilizationSummary:
    return get_fleet_utilization(db, organization_id=current_user.organization_id)


@router.get("/assignments", response_model=list[FleetAssignmentResponse])
def get_assignments(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permissions("fleet:read")),
    db: Session = Depends(get_db),
) -> list[FleetAssignmentResponse]:
    stmt = select(FleetAssignment).where(FleetAssignment.organization_id == current_user.organization_id)
    if status_filter:
        stmt = stmt.where(FleetAssignment.status == status_filter)
    rows = db.execute(stmt.order_by(FleetAssignment.assigned_at.desc())).scalars().all()
    return [FleetAssignmentResponse.model_validate(a) for a in rows]


@router.post("/assignments", response_model=FleetAssignmentResponse, status_code=status.HTTP_201_CREATED)
def post_assignment(
    payload: FleetAssignmentCreate,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> FleetAssignmentResponse:
    return create_fleet_assignment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/assignments/{assignment_id}/complete", response_model=FleetAssignmentResponse)
def post_complete_assignment(
    assignment_id: str,
    current_user: User = Depends(require_permissions("fleet:write")),
    db: Session = Depends(get_db),
) -> FleetAssignmentResponse:
    return complete_fleet_assignment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        assignment_id=assignment_id,
    )
