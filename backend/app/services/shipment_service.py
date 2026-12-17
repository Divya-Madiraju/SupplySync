"""Service layer for Shipment Management, PO/GRN generation, status lifecycle, and documents."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.procurement import GoodsReceipt, PurchaseOrder, PurchaseOrderItem
from app.models.shipment import Shipment, ShipmentDocument, ShipmentItem
from app.models.warehouse_inventory import Warehouse
from app.schemas.shipment import (
    ShipmentCreate,
    ShipmentDocumentCreate,
    ShipmentFromSourceRequest,
    ShipmentUpdate,
)
from app.services.auth_service import record_audit_event

VALID_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"allocated", "dispatched", "cancelled"},
    "allocated": {"dispatched", "cancelled"},
    "dispatched": {"in_transit", "at_hub", "delayed", "delivered", "cancelled"},
    "in_transit": {"at_hub", "out_for_delivery", "delayed", "delivered"},
    "at_hub": {"in_transit", "out_for_delivery", "delayed", "delivered"},
    "out_for_delivery": {"delivered", "delayed"},
    "delayed": {"in_transit", "at_hub", "out_for_delivery", "delivered"},
    "delivered": set(),
    "cancelled": set(),
}


def generate_shipment_number() -> str:
    """Generate a unique human-readable shipment identifier."""
    stamp = utc_now().strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"SHP-{stamp}-{suffix}"


def _validate_warehouse_if_present(db: Session, organization_id: str, warehouse_id: str | None) -> None:
    if not warehouse_id:
        return
    wh = db.execute(
        select(Warehouse.id).where(Warehouse.organization_id == organization_id, Warehouse.id == warehouse_id)
    ).scalar_one_or_none()
    if wh is None:
        raise ValidationDomainError("Warehouse not found in organization")


def create_shipment(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ShipmentCreate,
) -> Shipment:
    shipment_num = (payload.shipment_number or generate_shipment_number()).strip().upper()
    exists = db.execute(
        select(Shipment.id).where(
            Shipment.organization_id == organization_id,
            Shipment.shipment_number == shipment_num,
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Shipment number already exists", details={"shipment_number": shipment_num})

    _validate_warehouse_if_present(db, organization_id, payload.source_warehouse_id)
    _validate_warehouse_if_present(db, organization_id, payload.destination_warehouse_id)

    items: list[ShipmentItem] = []
    total_weight = Decimal("0.000")
    for item in payload.items:
        w = (item.unit_weight_kg or Decimal("0.000")) * Decimal(item.quantity_shipped)
        total_weight += w
        items.append(
            ShipmentItem(
                organization_id=organization_id,
                product_id=item.product_id,
                po_item_id=item.po_item_id,
                sku_snapshot=item.sku_snapshot.strip().upper(),
                description=item.description.strip(),
                quantity_shipped=item.quantity_shipped,
                unit_weight_kg=item.unit_weight_kg,
                lot_number=item.lot_number,
            )
        )

    shipment = Shipment(
        organization_id=organization_id,
        shipment_number=shipment_num,
        purchase_order_id=payload.purchase_order_id,
        goods_receipt_id=payload.goods_receipt_id,
        source_warehouse_id=payload.source_warehouse_id,
        destination_warehouse_id=payload.destination_warehouse_id,
        origin_name=payload.origin_name.strip(),
        origin_city=payload.origin_city,
        origin_country=payload.origin_country,
        origin_lat=payload.origin_lat,
        origin_lng=payload.origin_lng,
        destination_name=payload.destination_name.strip(),
        destination_city=payload.destination_city,
        destination_country=payload.destination_country,
        destination_lat=payload.destination_lat,
        destination_lng=payload.destination_lng,
        carrier_name=payload.carrier_name,
        priority=payload.priority,
        status="allocated" if items else "draft",
        scheduled_dispatch_at=payload.scheduled_dispatch_at,
        expected_delivery_at=payload.expected_delivery_at,
        estimated_delivery_at=payload.expected_delivery_at,
        total_weight_kg=total_weight,
        total_volume_cbm=payload.total_volume_cbm,
        notes=payload.notes,
        created_by_user_id=actor.id,
        items=items,
    )
    db.add(shipment)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="shipment.created",
        entity_type="shipment",
        entity_id=shipment.id,
        details={"shipment_number": shipment_num, "item_count": len(items)},
    )
    db.commit()
    return get_shipment(db, organization_id=organization_id, shipment_id=shipment.id)


def create_shipment_from_purchase_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    po_id: str,
    payload: ShipmentFromSourceRequest,
) -> Shipment:
    po = db.execute(
        select(PurchaseOrder)
        .where(PurchaseOrder.organization_id == organization_id, PurchaseOrder.id == po_id)
        .options(selectinload(PurchaseOrder.items))
    ).scalar_one_or_none()
    if po is None:
        raise NotFoundError("Purchase order not found")
    if po.status == "cancelled":
        raise ValidationDomainError("Cannot create shipment from cancelled purchase order")

    shipment_items = [
        {
            "product_id": item.product_id,
            "po_item_id": item.id,
            "sku_snapshot": item.sku_snapshot,
            "description": item.description,
            "quantity_shipped": item.quantity_ordered,
        }
        for item in po.items
    ]
    create_payload = ShipmentCreate(
        purchase_order_id=po.id,
        source_warehouse_id=payload.source_warehouse_id,
        destination_warehouse_id=payload.destination_warehouse_id,
        origin_name=payload.origin_name,
        destination_name=payload.destination_name,
        carrier_name=payload.carrier_name,
        priority=payload.priority,
        expected_delivery_at=payload.expected_delivery_at,
        notes=f"Generated from PO {po.po_number}",
        items=shipment_items,
    )
    return create_shipment(db, organization_id=organization_id, actor=actor, payload=create_payload)


def create_shipment_from_goods_receipt(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    grn_id: str,
    payload: ShipmentFromSourceRequest,
) -> Shipment:
    grn = db.execute(
        select(GoodsReceipt)
        .where(GoodsReceipt.organization_id == organization_id, GoodsReceipt.id == grn_id)
        .options(selectinload(GoodsReceipt.items))
    ).scalar_one_or_none()
    if grn is None:
        raise NotFoundError("Goods receipt not found")

    po_items_by_id = {
        item.id: item
        for item in db.execute(
            select(PurchaseOrderItem).where(
                PurchaseOrderItem.organization_id == organization_id,
                PurchaseOrderItem.purchase_order_id == grn.purchase_order_id,
            )
        )
        .scalars()
        .all()
    }
    shipment_items = []
    for grn_item in grn.items:
        if grn_item.quantity_received <= 0:
            continue
        po_item = po_items_by_id.get(grn_item.po_item_id)
        shipment_items.append(
            {
                "product_id": po_item.product_id if po_item else None,
                "po_item_id": grn_item.po_item_id,
                "sku_snapshot": po_item.sku_snapshot if po_item else "GRN-ITEM",
                "description": po_item.description if po_item else "Received Goods",
                "quantity_shipped": grn_item.quantity_received,
            }
        )
    if not shipment_items:
        raise ValidationDomainError("Goods receipt contains no accepted quantities to ship")

    create_payload = ShipmentCreate(
        purchase_order_id=grn.purchase_order_id,
        goods_receipt_id=grn.id,
        source_warehouse_id=payload.source_warehouse_id,
        destination_warehouse_id=payload.destination_warehouse_id,
        origin_name=payload.origin_name,
        destination_name=payload.destination_name,
        carrier_name=payload.carrier_name,
        priority=payload.priority,
        expected_delivery_at=payload.expected_delivery_at,
        notes=f"Generated from GRN {grn.grn_number}",
        items=shipment_items,
    )
    return create_shipment(db, organization_id=organization_id, actor=actor, payload=create_payload)


def get_shipment(db: Session, *, organization_id: str, shipment_id: str) -> Shipment:
    shipment = db.execute(
        select(Shipment)
        .where(Shipment.organization_id == organization_id, Shipment.id == shipment_id)
        .options(selectinload(Shipment.items), selectinload(Shipment.documents))
    ).scalar_one_or_none()
    if shipment is None:
        raise NotFoundError("Shipment not found")
    return shipment


def list_shipments(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    status_filter: str | None = None,
    priority: str | None = None,
    search: str | None = None,
) -> tuple[list[Shipment], PaginationMeta]:
    stmt = (
        select(Shipment)
        .where(Shipment.organization_id == organization_id)
        .options(selectinload(Shipment.items), selectinload(Shipment.documents))
    )
    if status_filter:
        stmt = stmt.where(Shipment.status == status_filter)
    if priority:
        stmt = stmt.where(Shipment.priority == priority)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Shipment.shipment_number.ilike(pattern),
                Shipment.origin_name.ilike(pattern),
                Shipment.destination_name.ilike(pattern),
                Shipment.carrier_name.ilike(pattern),
            )
        )
    stmt = stmt.order_by(Shipment.created_at.desc())
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta


def update_shipment(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    shipment_id: str,
    payload: ShipmentUpdate,
) -> Shipment:
    shipment = get_shipment(db, organization_id=organization_id, shipment_id=shipment_id)
    if payload.status and payload.status != shipment.status:
        allowed = VALID_STATUS_TRANSITIONS.get(shipment.status, set())
        if payload.status not in allowed:
            raise ValidationDomainError(
                f"Invalid shipment transition from '{shipment.status}' to '{payload.status}'"
            )
        shipment.status = payload.status
        if payload.status == "dispatched" and shipment.actual_dispatch_at is None:
            shipment.actual_dispatch_at = utc_now()
        if payload.status == "delivered" and shipment.actual_delivery_at is None:
            shipment.actual_delivery_at = utc_now()

    if payload.carrier_name is not None:
        shipment.carrier_name = payload.carrier_name
    if payload.priority is not None:
        shipment.priority = payload.priority
    if payload.expected_delivery_at is not None:
        shipment.expected_delivery_at = payload.expected_delivery_at
    if payload.estimated_delivery_at is not None:
        shipment.estimated_delivery_at = payload.estimated_delivery_at
    if payload.notes is not None:
        shipment.notes = payload.notes

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="shipment.updated",
        entity_type="shipment",
        entity_id=shipment.id,
        details={"status": shipment.status},
    )
    db.commit()
    return get_shipment(db, organization_id=organization_id, shipment_id=shipment.id)


def cancel_shipment(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    shipment_id: str,
    reason: str,
) -> Shipment:
    shipment = get_shipment(db, organization_id=organization_id, shipment_id=shipment_id)
    if shipment.status in {"delivered", "cancelled", "in_transit", "out_for_delivery"}:
        raise ValidationDomainError(f"Cannot cancel shipment in status '{shipment.status}'")

    shipment.status = "cancelled"
    shipment.cancellation_reason = reason.strip()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="shipment.cancelled",
        entity_type="shipment",
        entity_id=shipment.id,
        details={"reason": shipment.cancellation_reason},
    )
    db.commit()
    return get_shipment(db, organization_id=organization_id, shipment_id=shipment.id)


def add_shipment_document(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    shipment_id: str,
    payload: ShipmentDocumentCreate,
) -> ShipmentDocument:
    shipment = get_shipment(db, organization_id=organization_id, shipment_id=shipment_id)
    doc = ShipmentDocument(
        organization_id=organization_id,
        shipment_id=shipment.id,
        document_type=payload.document_type,
        document_number=payload.document_number.strip().upper(),
        title=payload.title.strip(),
        file_url=payload.file_url,
        uploaded_by_user_id=actor.id,
        notes=payload.notes,
    )
    db.add(doc)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="shipment.document_added",
        entity_type="shipment",
        entity_id=shipment.id,
        details={"document_number": doc.document_number, "type": doc.document_type},
    )
    db.commit()
    db.refresh(doc)
    return doc
