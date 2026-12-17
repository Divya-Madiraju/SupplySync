"""Service layer for Warehouse Management (WMS) and Inventory Control."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.product import Product
from app.models.warehouse_inventory import (
    InventoryItem,
    InventoryTransfer,
    StockMovement,
    StorageBin,
    Warehouse,
    WarehouseTask,
)
from app.schemas.warehouse_inventory import (
    InventoryCreateOrAdjust,
    InventoryItemResponse,
    InventoryTransferCreate,
    InventoryValuationSummary,
    StorageBinCreate,
    WarehouseCreate,
    WarehouseResponse,
    WarehouseTaskCreate,
    WarehouseTaskUpdate,
)
from app.services.auth_service import record_audit_event


def _to_warehouse_response(wh: Warehouse) -> WarehouseResponse:
    util = round((wh.occupied_units / wh.total_capacity_units) * 100, 2) if wh.total_capacity_units else 0.0
    return WarehouseResponse(
        id=wh.id,
        organization_id=wh.organization_id,
        code=wh.code,
        name=wh.name,
        region=wh.region,
        country=wh.country,
        city=wh.city,
        address=wh.address,
        total_capacity_units=wh.total_capacity_units,
        occupied_units=wh.occupied_units,
        supports_cold_chain=wh.supports_cold_chain,
        is_active=wh.is_active,
        utilization_pct=util,
        created_at=wh.created_at,
    )


def _classify_stock_status(item: InventoryItem) -> str:
    available = item.quantity_on_hand - item.quantity_reserved
    if item.quantity_on_hand <= 0 or available <= 0:
        return "out_of_stock"
    if available <= item.reorder_point:
        return "low_stock"
    if item.quantity_on_hand > item.max_stock_level:
        return "overstock"
    return "healthy"


def to_inventory_response(item: InventoryItem) -> InventoryItemResponse:
    return InventoryItemResponse(
        id=item.id,
        organization_id=item.organization_id,
        warehouse_id=item.warehouse_id,
        bin_id=item.bin_id,
        product_id=item.product_id,
        lot_number=item.lot_number,
        expiry_date=item.expiry_date,
        quantity_on_hand=item.quantity_on_hand,
        quantity_reserved=item.quantity_reserved,
        quantity_available=item.quantity_on_hand - item.quantity_reserved,
        reorder_point=item.reorder_point,
        safety_stock=item.safety_stock,
        max_stock_level=item.max_stock_level,
        unit_cost=item.unit_cost,
        stock_status=_classify_stock_status(item),
        updated_at=item.updated_at,
    )


def create_warehouse(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: WarehouseCreate,
) -> WarehouseResponse:
    code = payload.code.strip().upper()
    exists = db.execute(
        select(Warehouse.id).where(Warehouse.organization_id == organization_id, Warehouse.code == code)
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Warehouse code already exists", details={"code": code})

    wh = Warehouse(
        organization_id=organization_id,
        code=code,
        name=payload.name.strip(),
        region=payload.region.strip(),
        country=payload.country.strip(),
        city=payload.city,
        address=payload.address,
        total_capacity_units=payload.total_capacity_units,
        supports_cold_chain=payload.supports_cold_chain,
    )
    db.add(wh)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="warehouse.created",
        entity_type="warehouse",
        entity_id=wh.id,
        details={"code": code},
    )
    db.commit()
    db.refresh(wh)
    return _to_warehouse_response(wh)


def list_warehouses(db: Session, *, organization_id: str) -> list[WarehouseResponse]:
    rows = (
        db.execute(
            select(Warehouse)
            .where(Warehouse.organization_id == organization_id)
            .order_by(Warehouse.name.asc())
        )
        .scalars()
        .all()
    )
    return [_to_warehouse_response(w) for w in rows]


def _get_warehouse_orm(db: Session, *, organization_id: str, warehouse_id: str) -> Warehouse:
    wh = db.execute(
        select(Warehouse).where(Warehouse.organization_id == organization_id, Warehouse.id == warehouse_id)
    ).scalar_one_or_none()
    if wh is None:
        raise NotFoundError("Warehouse not found")
    return wh


def create_storage_bin(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    warehouse_id: str,
    payload: StorageBinCreate,
) -> StorageBin:
    wh = _get_warehouse_orm(db, organization_id=organization_id, warehouse_id=warehouse_id)
    bin_code = payload.bin_code.strip().upper()
    exists = db.execute(
        select(StorageBin.id).where(StorageBin.warehouse_id == wh.id, StorageBin.bin_code == bin_code)
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Storage bin code already exists in warehouse")

    storage_bin = StorageBin(
        organization_id=organization_id,
        warehouse_id=wh.id,
        bin_code=bin_code,
        zone=payload.zone.upper().strip(),
        aisle=payload.aisle,
        rack=payload.rack,
        bin_type=payload.bin_type,
        capacity_units=payload.capacity_units,
    )
    db.add(storage_bin)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="warehouse.bin_created",
        entity_type="storage_bin",
        entity_id=storage_bin.id,
    )
    db.commit()
    db.refresh(storage_bin)
    return storage_bin


def create_warehouse_task(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    warehouse_id: str,
    payload: WarehouseTaskCreate,
) -> WarehouseTask:
    wh = _get_warehouse_orm(db, organization_id=organization_id, warehouse_id=warehouse_id)
    task = WarehouseTask(
        organization_id=organization_id,
        warehouse_id=wh.id,
        task_type=payload.task_type,
        reference_code=payload.reference_code.strip().upper(),
        priority=payload.priority,
        notes=payload.notes,
    )
    db.add(task)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="warehouse.task_created",
        entity_type="warehouse_task",
        entity_id=task.id,
    )
    db.commit()
    db.refresh(task)
    return task


def update_warehouse_task(
    db: Session,
    *,
    organization_id: str,
    task_id: str,
    payload: WarehouseTaskUpdate,
) -> WarehouseTask:
    task = db.execute(
        select(WarehouseTask).where(
            WarehouseTask.organization_id == organization_id,
            WarehouseTask.id == task_id,
        )
    ).scalar_one_or_none()
    if task is None:
        raise NotFoundError("Warehouse task not found")
    task.status = payload.status
    db.commit()
    db.refresh(task)
    return task


def _recalculate_warehouse_occupancy(db: Session, warehouse: Warehouse) -> None:
    items = (
        db.execute(
            select(InventoryItem.quantity_on_hand).where(
                InventoryItem.organization_id == warehouse.organization_id,
                InventoryItem.warehouse_id == warehouse.id,
            )
        )
        .scalars()
        .all()
    )
    warehouse.occupied_units = int(sum(items))


def adjust_inventory(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: InventoryCreateOrAdjust,
    reference_type: str | None = None,
    reference_id: str | None = None,
    auto_commit: bool = True,
) -> InventoryItemResponse:
    wh = _get_warehouse_orm(db, organization_id=organization_id, warehouse_id=payload.warehouse_id)
    product = db.execute(
        select(Product).where(Product.organization_id == organization_id, Product.id == payload.product_id)
    ).scalar_one_or_none()
    if product is None:
        raise ValidationDomainError("Product not found in organization")

    stmt = select(InventoryItem).where(
        InventoryItem.organization_id == organization_id,
        InventoryItem.warehouse_id == wh.id,
        InventoryItem.product_id == product.id,
    )
    if payload.lot_number:
        stmt = stmt.where(InventoryItem.lot_number == payload.lot_number.strip())
        item = db.execute(stmt).scalar_one_or_none()
    else:
        item = db.execute(stmt.where(InventoryItem.lot_number.is_(None))).scalar_one_or_none()
        if item is None and payload.quantity_delta < 0:
            item = (
                db.execute(
                    select(InventoryItem)
                    .where(
                        InventoryItem.organization_id == organization_id,
                        InventoryItem.warehouse_id == wh.id,
                        InventoryItem.product_id == product.id,
                        InventoryItem.quantity_on_hand >= abs(payload.quantity_delta),
                    )
                    .order_by(InventoryItem.created_at.asc())
                )
                .scalars()
                .first()
            )
    if item is None:
        if payload.quantity_delta < 0:
            raise ValidationDomainError("Cannot deduct stock for an unstocked item")
        item = InventoryItem(
            organization_id=organization_id,
            warehouse_id=wh.id,
            bin_id=payload.bin_id,
            product_id=product.id,
            lot_number=payload.lot_number.strip() if payload.lot_number else None,
            expiry_date=payload.expiry_date,
            quantity_on_hand=0,
            reorder_point=payload.reorder_point if payload.reorder_point is not None else product.reorder_point,
            safety_stock=payload.safety_stock if payload.safety_stock is not None else product.safety_stock,
            max_stock_level=payload.max_stock_level or 1000,
            unit_cost=payload.unit_cost if payload.unit_cost is not None else product.unit_cost,
        )
        db.add(item)
        db.flush()

    new_qty = item.quantity_on_hand + payload.quantity_delta
    if new_qty < 0:
        raise ValidationDomainError(
            f"Insufficient stock: current {item.quantity_on_hand}, requested delta {payload.quantity_delta}"
        )
    item.quantity_on_hand = new_qty
    if payload.reorder_point is not None:
        item.reorder_point = payload.reorder_point
    if payload.safety_stock is not None:
        item.safety_stock = payload.safety_stock
    if payload.unit_cost is not None:
        item.unit_cost = payload.unit_cost

    movement = StockMovement(
        organization_id=organization_id,
        inventory_item_id=item.id,
        warehouse_id=wh.id,
        product_id=product.id,
        movement_type=payload.movement_type,
        quantity_delta=payload.quantity_delta,
        balance_after=new_qty,
        reference_type=reference_type,
        reference_id=reference_id,
        performed_by_user_id=actor.id,
        notes=payload.notes,
    )
    db.add(movement)
    db.flush()
    _recalculate_warehouse_occupancy(db, wh)

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action=f"inventory.{payload.movement_type}",
        entity_type="inventory_item",
        entity_id=item.id,
        details={"delta": payload.quantity_delta, "balance_after": new_qty},
    )
    if auto_commit:
        db.commit()
        db.refresh(item)
    return to_inventory_response(item)


def list_inventory(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    warehouse_id: str | None = None,
    low_stock_only: bool = False,
) -> tuple[list[InventoryItemResponse], PaginationMeta]:
    stmt = select(InventoryItem).where(InventoryItem.organization_id == organization_id)
    if warehouse_id:
        stmt = stmt.where(InventoryItem.warehouse_id == warehouse_id)
    if low_stock_only:
        stmt = stmt.where(
            (InventoryItem.quantity_on_hand - InventoryItem.quantity_reserved) <= InventoryItem.reorder_point
        )
    stmt = stmt.order_by(InventoryItem.updated_at.desc())
    rows, meta = paginate_select(db, stmt, pagination)
    return [to_inventory_response(item) for item in rows], meta


def create_and_dispatch_transfer(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: InventoryTransferCreate,
) -> InventoryTransfer:
    if payload.source_warehouse_id == payload.destination_warehouse_id:
        raise ValidationDomainError("Source and destination warehouses must differ")

    tnum = payload.transfer_number.strip().upper()
    dup = db.execute(
        select(InventoryTransfer.id).where(
            InventoryTransfer.organization_id == organization_id,
            InventoryTransfer.transfer_number == tnum,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Transfer number already exists")

    _get_warehouse_orm(db, organization_id=organization_id, warehouse_id=payload.source_warehouse_id)
    _get_warehouse_orm(db, organization_id=organization_id, warehouse_id=payload.destination_warehouse_id)

    transfer = InventoryTransfer(
        organization_id=organization_id,
        transfer_number=tnum,
        source_warehouse_id=payload.source_warehouse_id,
        destination_warehouse_id=payload.destination_warehouse_id,
        product_id=payload.product_id,
        quantity=payload.quantity,
        status="in_transit",
        requested_by_user_id=actor.id,
        notes=payload.notes,
    )
    db.add(transfer)
    db.flush()

    # Deduct from source warehouse atomically
    adjust_inventory(
        db,
        organization_id=organization_id,
        actor=actor,
        payload=InventoryCreateOrAdjust(
            warehouse_id=payload.source_warehouse_id,
            product_id=payload.product_id,
            quantity_delta=-payload.quantity,
            movement_type="adjustment",
            notes=f"Transfer out {tnum}",
        ),
        reference_type="inventory_transfer",
        reference_id=transfer.id,
        auto_commit=False,
    )
    db.commit()
    db.refresh(transfer)
    return transfer


def complete_transfer(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    transfer_id: str,
) -> InventoryTransfer:
    transfer = db.execute(
        select(InventoryTransfer).where(
            InventoryTransfer.organization_id == organization_id,
            InventoryTransfer.id == transfer_id,
        )
    ).scalar_one_or_none()
    if transfer is None:
        raise NotFoundError("Inventory transfer not found")
    if transfer.status != "in_transit":
        raise ValidationDomainError(f"Transfer cannot be completed from status '{transfer.status}'")

    adjust_inventory(
        db,
        organization_id=organization_id,
        actor=actor,
        payload=InventoryCreateOrAdjust(
            warehouse_id=transfer.destination_warehouse_id,
            product_id=transfer.product_id,
            quantity_delta=transfer.quantity,
            movement_type="receipt",
            notes=f"Transfer in {transfer.transfer_number}",
        ),
        reference_type="inventory_transfer",
        reference_id=transfer.id,
        auto_commit=False,
    )
    transfer.status = "completed"
    transfer.completed_at = utc_now()
    db.commit()
    db.refresh(transfer)
    return transfer


def get_inventory_valuation_summary(db: Session, *, organization_id: str) -> InventoryValuationSummary:
    items = (
        db.execute(select(InventoryItem).where(InventoryItem.organization_id == organization_id))
        .scalars()
        .all()
    )
    total_units = sum(i.quantity_on_hand for i in items)
    total_value = sum((Decimal(i.quantity_on_hand) * i.unit_cost for i in items), Decimal("0.00"))
    statuses = [_classify_stock_status(i) for i in items]
    return InventoryValuationSummary(
        total_skus_stocked=len(items),
        total_units_on_hand=total_units,
        total_inventory_value=total_value.quantize(Decimal("0.01")),
        low_stock_count=sum(1 for s in statuses if s == "low_stock"),
        out_of_stock_count=sum(1 for s in statuses if s == "out_of_stock"),
        overstock_count=sum(1 for s in statuses if s == "overstock"),
    )
