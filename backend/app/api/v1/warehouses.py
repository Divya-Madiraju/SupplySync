"""Warehouse Management System (WMS) REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.models.warehouse_inventory import StorageBin, WarehouseTask
from app.schemas.warehouse_inventory import (
    StorageBinCreate,
    StorageBinResponse,
    WarehouseCreate,
    WarehouseResponse,
    WarehouseTaskCreate,
    WarehouseTaskResponse,
    WarehouseTaskUpdate,
)
from app.services.warehouse_inventory_service import (
    create_storage_bin,
    create_warehouse,
    create_warehouse_task,
    list_warehouses,
    update_warehouse_task,
)

router = APIRouter(prefix="/warehouses")


@router.get("", response_model=list[WarehouseResponse])
def get_warehouses(
    current_user: User = Depends(require_permissions("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseResponse]:
    return list_warehouses(db, organization_id=current_user.organization_id)


@router.post("", response_model=WarehouseResponse, status_code=status.HTTP_201_CREATED)
def post_warehouse(
    payload: WarehouseCreate,
    current_user: User = Depends(require_permissions("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseResponse:
    return create_warehouse(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/{warehouse_id}/bins", response_model=list[StorageBinResponse])
def get_warehouse_bins(
    warehouse_id: str,
    current_user: User = Depends(require_permissions("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[StorageBinResponse]:
    bins = (
        db.execute(
            select(StorageBin)
            .where(
                StorageBin.organization_id == current_user.organization_id,
                StorageBin.warehouse_id == warehouse_id,
            )
            .order_by(StorageBin.bin_code.asc())
        )
        .scalars()
        .all()
    )
    return [StorageBinResponse.model_validate(b) for b in bins]


@router.post("/{warehouse_id}/bins", response_model=StorageBinResponse, status_code=status.HTTP_201_CREATED)
def post_warehouse_bin(
    warehouse_id: str,
    payload: StorageBinCreate,
    current_user: User = Depends(require_permissions("warehouses:write")),
    db: Session = Depends(get_db),
) -> StorageBinResponse:
    return create_storage_bin(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        warehouse_id=warehouse_id,
        payload=payload,
    )


@router.get("/{warehouse_id}/tasks", response_model=list[WarehouseTaskResponse])
def get_warehouse_tasks(
    warehouse_id: str,
    current_user: User = Depends(require_permissions("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseTaskResponse]:
    tasks = (
        db.execute(
            select(WarehouseTask)
            .where(
                WarehouseTask.organization_id == current_user.organization_id,
                WarehouseTask.warehouse_id == warehouse_id,
            )
            .order_by(WarehouseTask.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [WarehouseTaskResponse.model_validate(t) for t in tasks]


@router.post("/{warehouse_id}/tasks", response_model=WarehouseTaskResponse, status_code=status.HTTP_201_CREATED)
def post_warehouse_task(
    warehouse_id: str,
    payload: WarehouseTaskCreate,
    current_user: User = Depends(require_permissions("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseTaskResponse:
    return create_warehouse_task(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        warehouse_id=warehouse_id,
        payload=payload,
    )


@router.patch("/tasks/{task_id}", response_model=WarehouseTaskResponse)
def patch_warehouse_task(
    task_id: str,
    payload: WarehouseTaskUpdate,
    current_user: User = Depends(require_permissions("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseTaskResponse:
    return update_warehouse_task(
        db,
        organization_id=current_user.organization_id,
        task_id=task_id,
        payload=payload,
    )
