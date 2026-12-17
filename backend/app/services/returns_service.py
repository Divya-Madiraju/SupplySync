"""Service layer for Reverse Logistics, RMAs, and Return Items."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.returns import ReturnAuthorization, ReturnItem
from app.models.shipment import Shipment
from app.models.supplier import Supplier
from app.models.warehouse_inventory import Warehouse
from app.schemas.returns import ReturnAuthorizationCreate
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
