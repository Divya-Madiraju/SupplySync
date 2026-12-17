"""Service layer for Quality Control Inspections."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.procurement import GoodsReceipt, PurchaseOrder
from app.models.product import Product
from app.models.quality import InspectionChecklistItem, QualityDefect, QualityInspection
from app.models.supplier import Supplier
from app.models.warehouse_inventory import Warehouse
from app.schemas.quality import (
    ChecklistItemCreate,
    QualityDefectCreate,
    QualityDefectUpdate,
    QualityInspectionCreate,
    QualityInspectionUpdate,
)
from app.services.auth_service import record_audit_event


def _derive_disposition(inspected: int, accepted: int, rejected: int) -> tuple[str, Decimal]:
    if accepted + rejected > inspected:
        raise ValidationDomainError(
            "Accepted + rejected quantities cannot exceed inspected_quantity",
            details={"inspected": inspected, "accepted": accepted, "rejected": rejected},
        )
    score = (
        (Decimal(accepted) / Decimal(inspected) * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if inspected > 0
        else Decimal("100.00")
    )
    if accepted == inspected:
        disp = "accepted"
    elif rejected == inspected:
        disp = "rejected"
    elif accepted > 0 or rejected > 0:
        disp = "partially_accepted"
    else:
        disp = "pending"
    return disp, score


def list_inspections(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    search: str | None = None,
    disposition: str | None = None,
    supplier_id: str | None = None,
) -> tuple[list[QualityInspection], PaginationMeta]:
    stmt = (
        select(QualityInspection)
        .where(QualityInspection.organization_id == organization_id)
        .options(
            selectinload(QualityInspection.checklist_items),
            selectinload(QualityInspection.defects),
        )
    )
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                QualityInspection.inspection_number.ilike(term),
                QualityInspection.lot_number.ilike(term),
            )
        )
    if disposition:
        stmt = stmt.where(QualityInspection.disposition == disposition)
    if supplier_id:
        stmt = stmt.where(QualityInspection.supplier_id == supplier_id)
    stmt = stmt.order_by(QualityInspection.inspected_at.desc())
    return paginate_select(db, stmt, pagination)


def get_inspection(
    db: Session,
    *,
    organization_id: str,
    inspection_id: str,
) -> QualityInspection:
    row = (
        db.execute(
            select(QualityInspection)
            .where(
                QualityInspection.id == inspection_id,
                QualityInspection.organization_id == organization_id,
            )
            .options(
                selectinload(QualityInspection.checklist_items),
                selectinload(QualityInspection.defects),
            )
        )
        .scalar_one_or_none()
    )
    if row is None:
        raise NotFoundError("Quality inspection not found", details={"inspection_id": inspection_id})
    return row


def create_inspection(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: QualityInspectionCreate,
) -> QualityInspection:
    supplier_id = payload.supplier_id
    po_id = payload.purchase_order_id

    if payload.goods_receipt_id:
        grn = db.execute(
            select(GoodsReceipt).where(
                GoodsReceipt.id == payload.goods_receipt_id,
                GoodsReceipt.organization_id == organization_id,
            )
        ).scalar_one_or_none()
        if grn is None:
            raise NotFoundError("Goods receipt not found", details={"goods_receipt_id": payload.goods_receipt_id})
        po_id = po_id or grn.purchase_order_id

    if po_id:
        po = db.execute(
            select(PurchaseOrder).where(
                PurchaseOrder.id == po_id,
                PurchaseOrder.organization_id == organization_id,
            )
        ).scalar_one_or_none()
        if po is None:
            raise NotFoundError("Purchase order not found", details={"purchase_order_id": po_id})
        supplier_id = supplier_id or po.supplier_id

    if supplier_id:
        sup = db.execute(
            select(Supplier.id).where(Supplier.id == supplier_id, Supplier.organization_id == organization_id)
        ).scalar_one_or_none()
        if sup is None:
            raise NotFoundError("Supplier not found", details={"supplier_id": supplier_id})

    if payload.warehouse_id:
        wh = db.execute(
            select(Warehouse.id).where(Warehouse.id == payload.warehouse_id, Warehouse.organization_id == organization_id)
        ).scalar_one_or_none()
        if wh is None:
            raise NotFoundError("Warehouse not found", details={"warehouse_id": payload.warehouse_id})

    if payload.product_id:
        pr = db.execute(
            select(Product.id).where(Product.id == payload.product_id, Product.organization_id == organization_id)
        ).scalar_one_or_none()
        if pr is None:
            raise NotFoundError("Product not found", details={"product_id": payload.product_id})

    insp_num = (
        payload.inspection_number.strip().upper()
        if payload.inspection_number
        else f"QC-{uuid4().hex[:8].upper()}"
    )
    dup = db.execute(
        select(QualityInspection.id).where(
            QualityInspection.organization_id == organization_id,
            QualityInspection.inspection_number == insp_num,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Inspection number already exists", details={"inspection_number": insp_num})

    disp, score = _derive_disposition(
        payload.inspected_quantity, payload.accepted_quantity, payload.rejected_quantity
    )

    inspection = QualityInspection(
        organization_id=organization_id,
        inspection_number=insp_num,
        inspection_type=payload.inspection_type,
        goods_receipt_id=payload.goods_receipt_id,
        purchase_order_id=po_id,
        supplier_id=supplier_id,
        warehouse_id=payload.warehouse_id,
        product_id=payload.product_id,
        lot_number=payload.lot_number,
        inspected_quantity=payload.inspected_quantity,
        accepted_quantity=payload.accepted_quantity,
        rejected_quantity=payload.rejected_quantity,
        quality_score=score,
        disposition=disp,
        inspector_user_id=actor.id,
        notes=payload.notes,
    )
    db.add(inspection)
    db.flush()

    for item in payload.checklist_items:
        db.add(
            InspectionChecklistItem(
                organization_id=organization_id,
                inspection_id=inspection.id,
                criterion_name=item.criterion_name.strip(),
                expected_spec=item.expected_spec,
                observed_value=item.observed_value,
                passed=item.passed,
                notes=item.notes,
            )
        )

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="quality.inspection_created",
        entity_type="quality_inspection",
        entity_id=inspection.id,
    )
    db.commit()
    return get_inspection(db, organization_id=organization_id, inspection_id=inspection.id)


def update_inspection(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    inspection_id: str,
    payload: QualityInspectionUpdate,
) -> QualityInspection:
    insp = get_inspection(db, organization_id=organization_id, inspection_id=inspection_id)
    if payload.accepted_quantity is not None:
        insp.accepted_quantity = payload.accepted_quantity
    if payload.rejected_quantity is not None:
        insp.rejected_quantity = payload.rejected_quantity
    disp, score = _derive_disposition(
        insp.inspected_quantity, insp.accepted_quantity, insp.rejected_quantity
    )
    insp.quality_score = score
    insp.disposition = payload.disposition or disp
    if payload.notes is not None:
        insp.notes = payload.notes

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="quality.inspection_updated",
        entity_type="quality_inspection",
        entity_id=insp.id,
    )
    db.commit()
    return get_inspection(db, organization_id=organization_id, inspection_id=insp.id)


def add_checklist_item(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    inspection_id: str,
    payload: ChecklistItemCreate,
) -> InspectionChecklistItem:
    insp = get_inspection(db, organization_id=organization_id, inspection_id=inspection_id)
    item = InspectionChecklistItem(
        organization_id=organization_id,
        inspection_id=insp.id,
        criterion_name=payload.criterion_name.strip(),
        expected_spec=payload.expected_spec,
        observed_value=payload.observed_value,
        passed=payload.passed,
        notes=payload.notes,
    )
    db.add(item)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="quality.checklist_added",
        entity_type="inspection_checklist_item",
        entity_id=item.id,
    )
    db.commit()
    db.refresh(item)
    return item


def record_quality_defect(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    inspection_id: str,
    payload: QualityDefectCreate,
) -> QualityDefect:
    insp = get_inspection(db, organization_id=organization_id, inspection_id=inspection_id)
    defect = QualityDefect(
        organization_id=organization_id,
        inspection_id=insp.id,
        defect_code=payload.defect_code.strip().upper(),
        category=payload.category,
        severity=payload.severity,
        affected_quantity=payload.affected_quantity,
        quarantine_required=payload.quarantine_required,
        non_conformance_status="open",
        description=payload.description.strip(),
        root_cause=payload.root_cause,
    )
    db.add(defect)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="quality.defect_recorded",
        entity_type="quality_defect",
        entity_id=defect.id,
    )
    db.commit()
    db.refresh(defect)
    return defect


def list_defects(
    db: Session,
    *,
    organization_id: str,
    severity: str | None = None,
    status_filter: str | None = None,
) -> list[QualityDefect]:
    stmt = select(QualityDefect).where(QualityDefect.organization_id == organization_id)
    if severity:
        stmt = stmt.where(QualityDefect.severity == severity)
    if status_filter:
        stmt = stmt.where(QualityDefect.non_conformance_status == status_filter)
    return db.execute(stmt.order_by(QualityDefect.created_at.desc())).scalars().all()


def update_defect(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    defect_id: str,
    payload: QualityDefectUpdate,
) -> QualityDefect:
    defect = db.execute(
        select(QualityDefect).where(
            QualityDefect.id == defect_id,
            QualityDefect.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if defect is None:
        raise NotFoundError("Quality defect not found", details={"defect_id": defect_id})
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(defect, field, value)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="quality.defect_updated",
        entity_type="quality_defect",
        entity_id=defect.id,
    )
    db.commit()
    db.refresh(defect)
    return defect
