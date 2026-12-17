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
from app.models.returns import (
    DisposalRecord,
    RepairRefurbishmentOrder,
    ReturnAuthorization,
    ReturnInspection,
    ReturnItem,
)
from app.models.shipment import Shipment
from app.models.supplier import Supplier
from app.models.warehouse_inventory import InventoryItem, StockMovement, Warehouse
from app.schemas.returns import (
    DisposalRecordCreate,
    RepairOrderComplete,
    RepairOrderCreate,
    ReturnAuthorizationCreate,
    ReturnInspectionCreate,
    ReverseLogisticsAnalyticsResponse,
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


def _restock_warehouse_product(
    db: Session,
    *,
    organization_id: str,
    warehouse_id: str,
    product_id: str,
    lot_number: str | None,
    quantity: int,
    movement_type: str,
    reference_type: str,
    reference_id: str,
    actor_id: str,
    notes: str,
) -> None:
    """Increment warehouse inventory on hand and record an immutable StockMovement."""
    inv = db.execute(
        select(InventoryItem).where(
            InventoryItem.organization_id == organization_id,
            InventoryItem.warehouse_id == warehouse_id,
            InventoryItem.product_id == product_id,
        )
    ).scalar_one_or_none()
    if inv is None:
        inv = InventoryItem(
            organization_id=organization_id,
            warehouse_id=warehouse_id,
            product_id=product_id,
            lot_number=lot_number,
            quantity_on_hand=0,
        )
        db.add(inv)
        db.flush()
    inv.quantity_on_hand += quantity
    db.add(
        StockMovement(
            organization_id=organization_id,
            inventory_item_id=inv.id,
            warehouse_id=warehouse_id,
            product_id=product_id,
            movement_type=movement_type,
            quantity_delta=quantity,
            balance_after=inv.quantity_on_hand,
            reference_type=reference_type,
            reference_id=reference_id,
            performed_by_user_id=actor_id,
            notes=notes,
        )
    )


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

    if (
        payload.recommended_disposition == "restock"
        and payload.restock_quantity > 0
        and rma.warehouse_id
        and target_item
        and target_item.product_id
    ):
        _restock_warehouse_product(
            db,
            organization_id=organization_id,
            warehouse_id=rma.warehouse_id,
            product_id=target_item.product_id,
            lot_number=target_item.lot_number,
            quantity=payload.restock_quantity,
            movement_type="return_restock",
            reference_type="return_authorization",
            reference_id=rma.id,
            actor_id=actor.id,
            notes=f"Restocked from {rma.rma_number}",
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


def list_repair_orders(
    db: Session,
    *,
    organization_id: str,
    rma_id: str | None = None,
    status_filter: str | None = None,
) -> list[RepairRefurbishmentOrder]:
    stmt = select(RepairRefurbishmentOrder).where(
        RepairRefurbishmentOrder.organization_id == organization_id
    )
    if rma_id:
        stmt = stmt.where(RepairRefurbishmentOrder.rma_id == rma_id)
    if status_filter:
        stmt = stmt.where(RepairRefurbishmentOrder.status == status_filter)
    return db.execute(stmt.order_by(RepairRefurbishmentOrder.created_at.desc())).scalars().all()


def create_repair_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: RepairOrderCreate,
) -> RepairRefurbishmentOrder:
    rma = get_rma(db, organization_id=organization_id, rma_id=payload.rma_id)
    target_item: ReturnItem | None = None
    if payload.return_item_id:
        target_item = next((i for i in rma.items if i.id == payload.return_item_id), None)
        if target_item is None:
            raise NotFoundError(
                "Return item not found on RMA", details={"return_item_id": payload.return_item_id}
            )
    elif rma.items:
        target_item = rma.items[0]

    order = RepairRefurbishmentOrder(
        organization_id=organization_id,
        rma_id=rma.id,
        return_item_id=target_item.id if target_item else None,
        assigned_user_id=actor.id,
        order_number=f"RPR-{uuid4().hex[:8].upper()}",
        work_type=payload.work_type,
        status="queued",
        quantity=payload.quantity,
        repair_cost=payload.repair_cost,
        restock_on_complete=payload.restock_on_complete,
        notes=payload.notes,
    )
    db.add(order)
    db.flush()
    if target_item:
        target_item.disposition = payload.work_type
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.repair_created",
        entity_type="repair_refurbishment_order",
        entity_id=order.id,
    )
    db.commit()
    db.refresh(order)
    return order


def _get_repair_order(
    db: Session, *, organization_id: str, repair_id: str
) -> RepairRefurbishmentOrder:
    order = db.execute(
        select(RepairRefurbishmentOrder).where(
            RepairRefurbishmentOrder.organization_id == organization_id,
            RepairRefurbishmentOrder.id == repair_id,
        )
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Repair order not found", details={"repair_id": repair_id})
    return order


def start_repair_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    repair_id: str,
) -> RepairRefurbishmentOrder:
    order = _get_repair_order(db, organization_id=organization_id, repair_id=repair_id)
    if order.status != "queued":
        raise ValidationDomainError(
            "Only queued repair orders can be started", details={"status": order.status}
        )
    order.status = "in_progress"
    order.started_at = utc_now()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.repair_started",
        entity_type="repair_refurbishment_order",
        entity_id=order.id,
    )
    db.commit()
    db.refresh(order)
    return order


def complete_repair_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    repair_id: str,
    payload: RepairOrderComplete,
) -> RepairRefurbishmentOrder:
    order = _get_repair_order(db, organization_id=organization_id, repair_id=repair_id)
    if order.status not in ("queued", "in_progress"):
        raise ValidationDomainError(
            "Repair order is already finalized", details={"status": order.status}
        )
    if payload.repair_cost is not None:
        order.repair_cost = payload.repair_cost
    if payload.notes:
        order.notes = f"{order.notes or ''}\n{payload.notes}".strip()
    order.completed_at = utc_now()
    order.status = "scrapped" if payload.outcome == "scrap" else "completed"

    rma = get_rma(db, organization_id=organization_id, rma_id=order.rma_id)
    rma.actual_cost = (rma.actual_cost or Decimal("0.00")) + order.repair_cost

    target_item = (
        next((i for i in rma.items if i.id == order.return_item_id), None)
        if order.return_item_id
        else None
    )
    if target_item:
        target_item.disposition = (
            "dispose" if payload.outcome == "scrap" else order.work_type
        )
        if (
            payload.outcome in ("repaired", "refurbished")
            and order.restock_on_complete
            and rma.warehouse_id
            and target_item.product_id
        ):
            _restock_warehouse_product(
                db,
                organization_id=organization_id,
                warehouse_id=rma.warehouse_id,
                product_id=target_item.product_id,
                lot_number=target_item.lot_number,
                quantity=order.quantity,
                movement_type="refurbish_restock",
                reference_type="repair_refurbishment_order",
                reference_id=order.id,
                actor_id=actor.id,
                notes=f"Restocked from repair order {order.order_number}",
            )

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.repair_completed",
        entity_type="repair_refurbishment_order",
        entity_id=order.id,
    )
    db.commit()
    db.refresh(order)
    return order


def list_disposals(
    db: Session,
    *,
    organization_id: str,
    rma_id: str | None = None,
) -> list[DisposalRecord]:
    stmt = select(DisposalRecord).where(DisposalRecord.organization_id == organization_id)
    if rma_id:
        stmt = stmt.where(DisposalRecord.rma_id == rma_id)
    return db.execute(stmt.order_by(DisposalRecord.created_at.desc())).scalars().all()


def create_disposal_record(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: DisposalRecordCreate,
) -> DisposalRecord:
    rma = get_rma(db, organization_id=organization_id, rma_id=payload.rma_id)
    target_item: ReturnItem | None = None
    if payload.return_item_id:
        target_item = next((i for i in rma.items if i.id == payload.return_item_id), None)
        if target_item is None:
            raise NotFoundError(
                "Return item not found on RMA", details={"return_item_id": payload.return_item_id}
            )
    elif rma.items:
        target_item = rma.items[0]

    rec = DisposalRecord(
        organization_id=organization_id,
        rma_id=rma.id,
        return_item_id=target_item.id if target_item else None,
        approved_by_user_id=actor.id,
        disposal_number=f"DSP-{uuid4().hex[:8].upper()}",
        disposal_method=payload.disposal_method,
        quantity=payload.quantity,
        disposal_cost=payload.disposal_cost,
        salvage_value=payload.salvage_value,
        status="pending",
        notes=payload.notes,
    )
    db.add(rec)
    db.flush()

    if target_item:
        target_item.disposition = "dispose"
    net_delta = payload.disposal_cost - payload.salvage_value
    updated_actual = (rma.actual_cost or Decimal("0.00")) + net_delta
    rma.actual_cost = updated_actual if updated_actual >= Decimal("0.00") else Decimal("0.00")

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.disposal_created",
        entity_type="disposal_record",
        entity_id=rec.id,
    )
    db.commit()
    db.refresh(rec)
    return rec


def complete_disposal_record(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    disposal_id: str,
) -> DisposalRecord:
    rec = db.execute(
        select(DisposalRecord).where(
            DisposalRecord.organization_id == organization_id,
            DisposalRecord.id == disposal_id,
        )
    ).scalar_one_or_none()
    if rec is None:
        raise NotFoundError("Disposal record not found", details={"disposal_id": disposal_id})
    if rec.status == "completed":
        raise ValidationDomainError("Disposal record already completed", details={"status": rec.status})
    rec.status = "completed"
    rec.disposed_at = utc_now()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="returns.disposal_completed",
        entity_type="disposal_record",
        entity_id=rec.id,
    )
    db.commit()
    db.refresh(rec)
    return rec


def get_reverse_logistics_analytics(
    db: Session, *, organization_id: str
) -> ReverseLogisticsAnalyticsResponse:
    rmas = (
        db.execute(
            select(ReturnAuthorization)
            .where(ReturnAuthorization.organization_id == organization_id)
            .options(selectinload(ReturnAuthorization.items))
        )
        .scalars()
        .all()
    )
    repairs = (
        db.execute(
            select(RepairRefurbishmentOrder).where(
                RepairRefurbishmentOrder.organization_id == organization_id
            )
        )
        .scalars()
        .all()
    )
    disposals = (
        db.execute(
            select(DisposalRecord).where(DisposalRecord.organization_id == organization_id)
        )
        .scalars()
        .all()
    )

    reason_counts: dict[str, int] = {}
    disposition_counts: dict[str, int] = {}
    for rma in rmas:
        reason_counts[rma.reason_code] = reason_counts.get(rma.reason_code, 0) + 1
        for item in rma.items:
            disposition_counts[item.disposition] = disposition_counts.get(item.disposition, 0) + item.quantity_returned

    total_est = sum((r.estimated_cost for r in rmas), Decimal("0.00"))
    total_act = sum((r.actual_cost for r in rmas), Decimal("0.00"))
    total_rep = sum((o.repair_cost for o in repairs), Decimal("0.00"))
    total_disp = sum((d.disposal_cost for d in disposals), Decimal("0.00"))
    total_salv = sum((d.salvage_value for d in disposals), Decimal("0.00"))

    completed_count = sum(1 for r in rmas if r.status == "completed")
    rejected_count = sum(1 for r in rmas if r.status == "rejected")
    open_count = len(rmas) - completed_count - rejected_count

    return ReverseLogisticsAnalyticsResponse(
        total_rmas=len(rmas),
        open_rmas=open_count,
        completed_rmas=completed_count,
        rejected_rmas=rejected_count,
        total_estimated_cost=total_est,
        total_actual_cost=total_act,
        total_repair_cost=total_rep,
        total_disposal_cost=total_disp,
        total_salvage_value=total_salv,
        net_reverse_cost=total_act + total_rep + total_disp - total_salv,
        return_rate_by_reason=reason_counts,
        dispositions=disposition_counts,
    )
