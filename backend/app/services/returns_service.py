"""Service layer for Reverse Logistics, RMAs, and Return Items."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.returns import ReturnAuthorization, ReturnInspection, ReturnItem
from app.models.shipment import Shipment
from app.models.supplier import Supplier
from app.models.warehouse_inventory import InventoryItem, StockMovement, Warehouse
from app.schemas.returns import (
    ReturnAuthorizationCreate,
    ReturnInspectionCreate,
    RmaApproveRequest,
    RmaReplacementRequest,
)
from app.services.auth_service import record_audit_event


def list_rmas(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    search: str | None = None,
    status_filter: str | None = None,
    reason_code: str | None = None,
) -> tuple[list[ReturnAuthorization], PaginationMeta]:
    stmt = (
        select(ReturnAuthorization)
        .where(ReturnAuthorization.organization_id == organization_id)
        .options(selectinload(ReturnAuthorization.items))
    )
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(ReturnAuthorization.rma_number.ilike(term)))
    if status_filter:
        stmt = stmt.where(ReturnAuthorization.status == status_filter)
    if reason_code:
        stmt = stmt.where(ReturnAuthorization.reason_code == reason_code)
    stmt = stmt.order_by(ReturnAuthorization.requested_at.desc())
    return paginate_select(db, stmt, pagination)


def get_rma(
    db: Session,
    *,
    organization_id: str,
    rma_id: str,
) -> ReturnAuthorization:
    row = (
        db.execute(
            select(ReturnAuthorization)
            .where(
                ReturnAuthorization.id == rma_id,
                ReturnAuthorization.organization_id == organization_id,
            )
            .options(selectinload(ReturnAuthorization.items))
        )
        .scalar_one_or_none()
    )
    if row is None:
        raise NotFoundError("Return authorization not found", details={"rma_id": rma_id})
    return row


def create_rma(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ReturnAuthorizationCreate,
) -> ReturnAuthorization:
    if payload.shipment_id:
        shp = db.execute(
            select(Shipment.id).where(
                Shipment.id == payload.shipment_id, Shipment.organization_id == organization_id
            )
        ).scalar_one_or_none()
        if shp is None:
            raise NotFoundError("Shipment not found", details={"shipment_id": payload.shipment_id})
    if payload.warehouse_id:
        wh = db.execute(
            select(Warehouse.id).where(
                Warehouse.id == payload.warehouse_id, Warehouse.organization_id == organization_id
            )
        ).scalar_one_or_none()
        if wh is None:
            raise NotFoundError("Warehouse not found", details={"warehouse_id": payload.warehouse_id})
    if payload.supplier_id:
        sup = db.execute(
            select(Supplier.id).where(
                Supplier.id == payload.supplier_id, Supplier.organization_id == organization_id
            )
        ).scalar_one_or_none()
        if sup is None:
            raise NotFoundError("Supplier not found", details={"supplier_id": payload.supplier_id})

    rma_num = (
        payload.rma_number.strip().upper()
        if payload.rma_number
        else f"RMA-{uuid4().hex[:8].upper()}"
    )
    dup = db.execute(
        select(ReturnAuthorization.id).where(
            ReturnAuthorization.organization_id == organization_id,
            ReturnAuthorization.rma_number == rma_num,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("RMA number already exists", details={"rma_number": rma_num})

    rma = ReturnAuthorization(
        organization_id=organization_id,
        rma_number=rma_num,
        shipment_id=payload.shipment_id,
        warehouse_id=payload.warehouse_id,
        supplier_id=payload.supplier_id,
        return_type=payload.return_type,
        reason_code=payload.reason_code,
        estimated_cost=payload.estimated_cost,
        currency=payload.currency.upper(),
        notes=payload.notes,
    )
    db.add(rma)
    db.flush()

    for it in payload.items:
        db.add(
            ReturnItem(
                organization_id=organization_id,
                rma_id=rma.id,
                product_id=it.product_id,
                sku_snapshot=it.sku_snapshot.strip(),
                lot_number=it.lot_number,
                quantity_returned=it.quantity_returned,
                condition_reported=it.condition_reported,
            )
        )

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.rma_created",
        entity_type="return_authorization",
        entity_id=rma.id,
    )
    db.commit()
    return get_rma(db, organization_id=organization_id, rma_id=rma.id)


def approve_rma(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    rma_id: str,
    payload: RmaApproveRequest | None = None,
) -> ReturnAuthorization:
    rma = get_rma(db, organization_id=organization_id, rma_id=rma_id)
    if rma.status != "requested":
        raise ValidationDomainError("Only requested RMAs can be approved", details={"status": rma.status})
    rma.status = "approved"
    rma.approved_at = utc_now()

    if payload and payload.create_return_shipment:
        shp = Shipment(
            organization_id=organization_id,
            shipment_number=f"RET-{uuid4().hex[:8].upper()}",
            destination_warehouse_id=rma.warehouse_id,
            origin_name=payload.origin_name or "Customer Return Origin",
            destination_name=payload.destination_name or "Returns Consolidation Hub",
            carrier_name=payload.carrier_name,
            status="dispatched",
            notes=f"Reverse logistics return for {rma.rma_number}",
            created_by_user_id=actor.id,
        )
        db.add(shp)
        db.flush()
        rma.return_shipment_id = shp.id
        rma.status = "in_transit"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.rma_approved",
        entity_type="return_authorization",
        entity_id=rma.id,
    )
    db.commit()
    return get_rma(db, organization_id=organization_id, rma_id=rma.id)


def reject_rma(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    rma_id: str,
    reason: str,
) -> ReturnAuthorization:
    rma = get_rma(db, organization_id=organization_id, rma_id=rma_id)
    if rma.status != "requested":
        raise ValidationDomainError("Only requested RMAs can be rejected", details={"status": rma.status})
    rma.status = "rejected"
    rma.notes = f"{rma.notes or ''}\nRejected: {reason.strip()}".strip()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.rma_rejected",
        entity_type="return_authorization",
        entity_id=rma.id,
    )
    db.commit()
    return get_rma(db, organization_id=organization_id, rma_id=rma.id)


def receive_rma(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    rma_id: str,
) -> ReturnAuthorization:
    rma = get_rma(db, organization_id=organization_id, rma_id=rma_id)
    if rma.status not in ("approved", "in_transit"):
        raise ValidationDomainError("RMA must be approved or in_transit to receive", details={"status": rma.status})
    rma.status = "received"
    if rma.return_shipment_id:
        shp = db.execute(select(Shipment).where(Shipment.id == rma.return_shipment_id)).scalar_one_or_none()
        if shp:
            shp.status = "delivered"
            shp.actual_delivery_at = utc_now()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.rma_received",
        entity_type="return_authorization",
        entity_id=rma.id,
    )
    db.commit()
    return get_rma(db, organization_id=organization_id, rma_id=rma.id)


def issue_rma_replacement(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    rma_id: str,
    payload: RmaReplacementRequest,
) -> ReturnAuthorization:
    rma = get_rma(db, organization_id=organization_id, rma_id=rma_id)
    if rma.status not in ("approved", "in_transit", "received", "inspected"):
        raise ValidationDomainError("RMA not eligible for replacement dispatch", details={"status": rma.status})

    shp = Shipment(
        organization_id=organization_id,
        shipment_number=f"RPL-{uuid4().hex[:8].upper()}",
        source_warehouse_id=rma.warehouse_id,
        origin_name=payload.origin_name,
        destination_name=payload.destination_name,
        carrier_name=payload.carrier_name,
        status="allocated",
        notes=f"Replacement shipment for {rma.rma_number}",
        created_by_user_id=actor.id,
    )
    db.add(shp)
    db.flush()
    for item in rma.items:
        item.disposition = "replace"
    if payload.actual_cost is not None:
        rma.actual_cost = payload.actual_cost
    elif rma.actual_cost == Decimal("0.00"):
        rma.actual_cost = rma.estimated_cost
    rma.status = "completed"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.replacement_issued",
        entity_type="return_authorization",
        entity_id=rma.id,
    )
    db.commit()
    return get_rma(db, organization_id=organization_id, rma_id=rma.id)


def inspect_return(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    rma_id: str,
    payload: ReturnInspectionCreate,
) -> ReturnInspection:
    rma = get_rma(db, organization_id=organization_id, rma_id=rma_id)
    target_item: ReturnItem | None = None
    if payload.return_item_id:
        target_item = next((i for i in rma.items if i.id == payload.return_item_id), None)
        if target_item is None:
            raise NotFoundError("Return item not found on RMA", details={"return_item_id": payload.return_item_id})
    elif rma.items:
        target_item = rma.items[0]

    insp = ReturnInspection(
        organization_id=organization_id,
        rma_id=rma.id,
        return_item_id=target_item.id if target_item else None,
        inspector_user_id=actor.id,
        inspected_condition=payload.inspected_condition,
        recommended_disposition=payload.recommended_disposition,
        restock_quantity=payload.restock_quantity,
        notes=payload.notes,
    )
    db.add(insp)
    db.flush()

    if target_item:
        target_item.disposition = payload.recommended_disposition
    rma.status = "inspected"

    # Restock intact units directly into warehouse InventoryItem + StockMovement
    if (
        payload.recommended_disposition == "restock"
        and payload.restock_quantity > 0
        and rma.warehouse_id
        and target_item
        and target_item.product_id
    ):
        inv = db.execute(
            select(InventoryItem).where(
                InventoryItem.organization_id == organization_id,
                InventoryItem.warehouse_id == rma.warehouse_id,
                InventoryItem.product_id == target_item.product_id,
            )
        ).scalar_one_or_none()
        if inv is None:
            inv = InventoryItem(
                organization_id=organization_id,
                warehouse_id=rma.warehouse_id,
                product_id=target_item.product_id,
                lot_number=target_item.lot_number,
                quantity_on_hand=0,
            )
            db.add(inv)
            db.flush()
        inv.quantity_on_hand += payload.restock_quantity
        db.add(
            StockMovement(
                organization_id=organization_id,
                inventory_item_id=inv.id,
                warehouse_id=rma.warehouse_id,
                product_id=target_item.product_id,
                movement_type="return_restock",
                quantity_delta=payload.restock_quantity,
                balance_after=inv.quantity_on_hand,
                reference_type="return_authorization",
                reference_id=rma.id,
                performed_by_user_id=actor.id,
                notes=f"Restocked from {rma.rma_number}",
            )
        )

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.inspected",
        entity_type="return_inspection",
        entity_id=insp.id,
    )
    db.commit()
    db.refresh(insp)
    return insp


def list_rma_inspections(
    db: Session,
    *,
    organization_id: str,
    rma_id: str,
) -> list[ReturnInspection]:
    get_rma(db, organization_id=organization_id, rma_id=rma_id)
    return (
        db.execute(
            select(ReturnInspection)
            .where(
                ReturnInspection.organization_id == organization_id,
                ReturnInspection.rma_id == rma_id,
            )
            .order_by(ReturnInspection.inspected_at.desc())
        )
        .scalars()
        .all()
    )
