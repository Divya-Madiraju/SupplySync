"""Service layer for End-to-End Product & Batch Traceability."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.procurement import PurchaseOrder
from app.models.product import Product
from app.models.shipment import Shipment
from app.models.supplier import Supplier
from app.models.traceability import BatchOriginRecord, TraceabilityEvent
from app.models.warehouse_inventory import InventoryItem, Warehouse
from app.schemas.traceability import (
    BatchLineageReportResponse,
    BatchOriginCreate,
    BatchOriginResponse,
    TraceabilityEventCreate,
)
from app.services.auth_service import record_audit_event


def list_batches(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    search: str | None = None,
    status_filter: str | None = None,
) -> tuple[list[BatchOriginRecord], PaginationMeta]:
    stmt = (
        select(BatchOriginRecord)
        .where(BatchOriginRecord.organization_id == organization_id)
        .options(selectinload(BatchOriginRecord.events))
    )
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                BatchOriginRecord.batch_number.ilike(term),
                BatchOriginRecord.lot_number.ilike(term),
                BatchOriginRecord.origin_facility.ilike(term),
            )
        )
    if status_filter:
        stmt = stmt.where(BatchOriginRecord.status == status_filter)
    stmt = stmt.order_by(BatchOriginRecord.created_at.desc())
    return paginate_select(db, stmt, pagination)


def get_batch(db: Session, *, organization_id: str, batch_id: str) -> BatchOriginRecord:
    rec = (
        db.execute(
            select(BatchOriginRecord)
            .where(
                BatchOriginRecord.organization_id == organization_id,
                BatchOriginRecord.id == batch_id,
            )
            .options(selectinload(BatchOriginRecord.events))
        )
        .scalar_one_or_none()
    )
    if rec is None:
        raise NotFoundError("Batch origin record not found", details={"batch_id": batch_id})
    return rec


def create_batch_origin(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: BatchOriginCreate,
) -> BatchOriginRecord:
    prod = db.execute(
        select(Product).where(Product.organization_id == organization_id, Product.id == payload.product_id)
    ).scalar_one_or_none()
    if prod is None:
        raise NotFoundError("Product not found", details={"product_id": payload.product_id})

    batch_number = payload.batch_number or f"BAT-{uuid4().hex[:8].upper()}"
    dup = db.execute(
        select(BatchOriginRecord).where(
            BatchOriginRecord.organization_id == organization_id,
            BatchOriginRecord.batch_number == batch_number,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Batch number already exists", details={"batch_number": batch_number})

    if payload.supplier_id:
        sup = db.execute(
            select(Supplier).where(
                Supplier.organization_id == organization_id, Supplier.id == payload.supplier_id
            )
        ).scalar_one_or_none()
        if sup is None:
            raise NotFoundError("Supplier not found", details={"supplier_id": payload.supplier_id})

    if payload.purchase_order_id:
        po = db.execute(
            select(PurchaseOrder).where(
                PurchaseOrder.organization_id == organization_id,
                PurchaseOrder.id == payload.purchase_order_id,
            )
        ).scalar_one_or_none()
        if po is None:
            raise NotFoundError(
                "Purchase order not found", details={"purchase_order_id": payload.purchase_order_id}
            )

    inv_id: str | None = None
    if payload.warehouse_id and payload.lot_number:
        inv = db.execute(
            select(InventoryItem).where(
                InventoryItem.organization_id == organization_id,
                InventoryItem.warehouse_id == payload.warehouse_id,
                InventoryItem.product_id == payload.product_id,
                InventoryItem.lot_number == payload.lot_number,
            )
        ).scalar_one_or_none()
        if inv:
            inv_id = inv.id

    rec = BatchOriginRecord(
        organization_id=organization_id,
        batch_number=batch_number,
        lot_number=payload.lot_number or batch_number,
        product_id=payload.product_id,
        supplier_id=payload.supplier_id,
        purchase_order_id=payload.purchase_order_id,
        warehouse_id=payload.warehouse_id,
        inventory_item_id=inv_id,
        origin_country=payload.origin_country.upper(),
        origin_facility=payload.origin_facility,
        manufactured_date=payload.manufactured_date,
        expiry_date=payload.expiry_date,
        quantity_produced=payload.quantity_produced,
        status="active",
        notes=payload.notes,
    )
    db.add(rec)
    db.flush()

    db.add(
        TraceabilityEvent(
            organization_id=organization_id,
            batch_id=rec.id,
            stage="manufactured",
            location_name=payload.origin_facility or payload.origin_country.upper(),
            warehouse_id=payload.warehouse_id,
            actor_user_id=actor.id,
            notes="Batch origin registered",
        )
    )

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="traceability.batch_registered",
        entity_type="batch_origin_record",
        entity_id=rec.id,
    )
    db.commit()
    return get_batch(db, organization_id=organization_id, batch_id=rec.id)


def add_traceability_event(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    batch_id: str,
    payload: TraceabilityEventCreate,
) -> BatchOriginRecord:
    rec = get_batch(db, organization_id=organization_id, batch_id=batch_id)
    if payload.warehouse_id:
        wh = db.execute(
            select(Warehouse).where(
                Warehouse.organization_id == organization_id, Warehouse.id == payload.warehouse_id
            )
        ).scalar_one_or_none()
        if wh is None:
            raise NotFoundError("Warehouse not found", details={"warehouse_id": payload.warehouse_id})
        rec.warehouse_id = payload.warehouse_id

    if payload.shipment_id:
        shp = db.execute(
            select(Shipment).where(
                Shipment.organization_id == organization_id, Shipment.id == payload.shipment_id
            )
        ).scalar_one_or_none()
        if shp is None:
            raise NotFoundError("Shipment not found", details={"shipment_id": payload.shipment_id})

    ev = TraceabilityEvent(
        organization_id=organization_id,
        batch_id=rec.id,
        stage=payload.stage,
        location_name=payload.location_name,
        warehouse_id=payload.warehouse_id,
        shipment_id=payload.shipment_id,
        actor_user_id=actor.id,
        notes=payload.notes,
    )
    db.add(ev)
    if payload.stage == "recalled":
        rec.status = "recalled"
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="traceability.event_logged",
        entity_type="batch_origin_record",
        entity_id=rec.id,
    )
    db.commit()
    return get_batch(db, organization_id=organization_id, batch_id=rec.id)


def get_batch_lineage_report(
    db: Session, *, organization_id: str, batch_id: str
) -> BatchLineageReportResponse:
    rec = get_batch(db, organization_id=organization_id, batch_id=batch_id)
    prod = db.execute(select(Product).where(Product.id == rec.product_id)).scalar_one()
    sup = (
        db.execute(select(Supplier).where(Supplier.id == rec.supplier_id)).scalar_one_or_none()
        if rec.supplier_id
        else None
    )
    wh = (
        db.execute(select(Warehouse).where(Warehouse.id == rec.warehouse_id)).scalar_one_or_none()
        if rec.warehouse_id
        else None
    )
    inv_qty: int | None = None
    if rec.inventory_item_id:
        inv = db.execute(
            select(InventoryItem).where(InventoryItem.id == rec.inventory_item_id)
        ).scalar_one_or_none()
        if inv:
            inv_qty = inv.quantity_on_hand

    shp_ids = [ev.shipment_id for ev in rec.events if ev.shipment_id]
    shipment_numbers: list[str] = []
    if shp_ids:
        shps = db.execute(select(Shipment).where(Shipment.id.in_(shp_ids))).scalars().all()
        shipment_numbers = [s.shipment_number for s in shps]

    return BatchLineageReportResponse(
        batch=BatchOriginResponse.model_validate(rec),
        product_sku=prod.sku,
        product_name=prod.name,
        supplier_name=sup.name if sup else None,
        warehouse_name=wh.name if wh else None,
        inventory_on_hand=inv_qty,
        linked_shipments=shipment_numbers,
    )
