"""Warehouse Labor, Shift Scheduling & Productivity REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.labor import (
    WarehouseLaborAnalyticsResponse,
    WarehouseShiftCreate,
    WarehouseShiftResponse,
    WarehouseWorkerCreate,
    WarehouseWorkerResponse,
    WorkerAssignmentCompleteRequest,
    WorkerAssignmentCreate,
    WorkerAssignmentResponse,
    WorkerProductivityRecordResponse,
)
from app.services.warehouse_labor_service import (
    assign_worker_to_shift,
    complete_worker_assignment,
    create_shift,
    create_worker,
    get_labor_analytics,
    list_assignments,
    list_productivity_records,
    list_shifts,
    list_workers,
)

router = APIRouter(prefix="/warehouse-labor")


@router.get("/workers", response_model=list[WarehouseWorkerResponse])
def get_workers(
    warehouse_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseWorkerResponse]:
    return [
        WarehouseWorkerResponse.model_validate(w)
        for w in list_workers(db, organization_id=current_user.organization_id, warehouse_id=warehouse_id)
    ]


@router.post("/workers", response_model=WarehouseWorkerResponse, status_code=status.HTTP_201_CREATED)
def post_worker(
    payload: WarehouseWorkerCreate,
    current_user: User = Depends(require_permissions("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseWorkerResponse:
    w = create_worker(
        db, organization_id=current_user.organization_id, actor=current_user, payload=payload
    )
    return WarehouseWorkerResponse.model_validate(w)


@router.get("/shifts", response_model=list[WarehouseShiftResponse])
def get_shifts(
    warehouse_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseShiftResponse]:
    return [
        WarehouseShiftResponse.model_validate(s)
        for s in list_shifts(db, organization_id=current_user.organization_id, warehouse_id=warehouse_id)
    ]


@router.post("/shifts", response_model=WarehouseShiftResponse, status_code=status.HTTP_201_CREATED)
def post_shift(
    payload: WarehouseShiftCreate,
    current_user: User = Depends(require_permissions("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseShiftResponse:
    s = create_shift(
        db, organization_id=current_user.organization_id, actor=current_user, payload=payload
    )
    return WarehouseShiftResponse.model_validate(s)


@router.get("/assignments", response_model=list[WorkerAssignmentResponse])
def get_assignments(
    warehouse_id: str | None = Query(default=None),
    shift_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WorkerAssignmentResponse]:
    return [
        WorkerAssignmentResponse.model_validate(a)
        for a in list_assignments(
            db,
            organization_id=current_user.organization_id,
            warehouse_id=warehouse_id,
            shift_id=shift_id,
        )
    ]


@router.post("/assignments", response_model=WorkerAssignmentResponse, status_code=status.HTTP_201_CREATED)
def post_assignment(
    payload: WorkerAssignmentCreate,
    current_user: User = Depends(require_permissions("warehouses:write")),
    db: Session = Depends(get_db),
) -> WorkerAssignmentResponse:
    a = assign_worker_to_shift(
        db, organization_id=current_user.organization_id, actor=current_user, payload=payload
    )
    return WorkerAssignmentResponse.model_validate(a)


@router.post("/assignments/{assignment_id}/complete", response_model=WorkerAssignmentResponse)
def post_complete_assignment(
    assignment_id: str,
    payload: WorkerAssignmentCompleteRequest,
    current_user: User = Depends(require_permissions("warehouses:write")),
    db: Session = Depends(get_db),
) -> WorkerAssignmentResponse:
    a = complete_worker_assignment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        assignment_id=assignment_id,
        payload=payload,
    )
    return WorkerAssignmentResponse.model_validate(a)


@router.get("/productivity", response_model=list[WorkerProductivityRecordResponse])
def get_productivity(
    warehouse_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WorkerProductivityRecordResponse]:
    return [
        WorkerProductivityRecordResponse.model_validate(r)
        for r in list_productivity_records(
            db, organization_id=current_user.organization_id, warehouse_id=warehouse_id
        )
    ]


@router.get("/analytics", response_model=WarehouseLaborAnalyticsResponse)
def get_analytics(
    warehouse_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("warehouses:read")),
    db: Session = Depends(get_db),
) -> WarehouseLaborAnalyticsResponse:
    return get_labor_analytics(
        db, organization_id=current_user.organization_id, warehouse_id=warehouse_id
    )
