"""Service layer for end-to-end procurement workflows."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.procurement import (
    GoodsReceipt,
    GoodsReceiptItem,
    ProcurementBudget,
    PurchaseInvoice,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseRequisition,
    RequestForQuotation,
    SupplierQuotation,
)
from app.models.product import Product
from app.models.supplier import Supplier
from app.schemas.procurement import (
    BudgetCreate,
    GoodsReceiptCreate,
    ProcurementSummaryResponse,
    PurchaseInvoiceCreate,
    PurchaseOrderCreate,
    QuotationCreate,
    RequisitionCreate,
    RfqCreate,
)
from app.services.auth_service import record_audit_event


def create_budget(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: BudgetCreate,
) -> ProcurementBudget:
    dept = payload.department.strip()
    exists = db.execute(
        select(ProcurementBudget.id).where(
            ProcurementBudget.organization_id == organization_id,
            ProcurementBudget.fiscal_year == payload.fiscal_year,
            ProcurementBudget.department == dept,
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Budget already exists for this department and fiscal year")

    budget = ProcurementBudget(
        organization_id=organization_id,
        fiscal_year=payload.fiscal_year,
        department=dept,
        currency=payload.currency.upper(),
        allocated_amount=payload.allocated_amount,
    )
    db.add(budget)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.budget_created",
        entity_type="procurement_budget",
        entity_id=budget.id,
    )
    db.commit()
    db.refresh(budget)
    return budget


def list_budgets(db: Session, *, organization_id: str) -> list[ProcurementBudget]:
    return list(
        db.execute(
            select(ProcurementBudget)
            .where(ProcurementBudget.organization_id == organization_id)
            .order_by(ProcurementBudget.fiscal_year.desc(), ProcurementBudget.department.asc())
        )
        .scalars()
        .all()
    )


def create_requisition(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: RequisitionCreate,
) -> PurchaseRequisition:
    req_num = payload.requisition_number.strip().upper()
    exists = db.execute(
        select(PurchaseRequisition.id).where(
            PurchaseRequisition.organization_id == organization_id,
            PurchaseRequisition.requisition_number == req_num,
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Requisition number already exists")

    req = PurchaseRequisition(
        organization_id=organization_id,
        requisition_number=req_num,
        department=payload.department.strip(),
        requester_user_id=actor.id,
        priority=payload.priority,
        needed_by_date=payload.needed_by_date,
        estimated_total=payload.estimated_total,
        currency=payload.currency.upper(),
        status="submitted",
        notes=payload.notes,
    )
    db.add(req)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.requisition_created",
        entity_type="purchase_requisition",
        entity_id=req.id,
        details={"requisition_number": req_num},
    )
    db.commit()
    db.refresh(req)
    return req


def approve_requisition(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    requisition_id: str,
) -> PurchaseRequisition:
    req = db.execute(
        select(PurchaseRequisition).where(
            PurchaseRequisition.organization_id == organization_id,
            PurchaseRequisition.id == requisition_id,
        )
    ).scalar_one_or_none()
    if req is None:
        raise NotFoundError("Purchase requisition not found")
    if req.status not in {"submitted", "draft"}:
        raise ValidationDomainError(f"Requisition cannot be approved from status '{req.status}'")

    req.status = "approved"
    req.approved_by_user_id = actor.id
    req.approved_at = utc_now()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.requisition_approved",
        entity_type="purchase_requisition",
        entity_id=req.id,
    )
    db.commit()
    db.refresh(req)
    return req


def create_rfq(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: RfqCreate,
) -> RequestForQuotation:
    rfq_num = payload.rfq_number.strip().upper()
    exists = db.execute(
        select(RequestForQuotation.id).where(
            RequestForQuotation.organization_id == organization_id,
            RequestForQuotation.rfq_number == rfq_num,
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("RFQ number already exists")

    rfq = RequestForQuotation(
        organization_id=organization_id,
        rfq_number=rfq_num,
        title=payload.title.strip(),
        requisition_id=payload.requisition_id,
        due_date=payload.due_date,
        notes=payload.notes,
    )
    db.add(rfq)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.rfq_created",
        entity_type="rfq",
        entity_id=rfq.id,
    )
    db.commit()
    db.refresh(rfq)
    return rfq


def add_supplier_quotation(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    rfq_id: str,
    payload: QuotationCreate,
) -> SupplierQuotation:
    rfq = db.execute(
        select(RequestForQuotation).where(
            RequestForQuotation.organization_id == organization_id,
            RequestForQuotation.id == rfq_id,
        )
    ).scalar_one_or_none()
    if rfq is None:
        raise NotFoundError("RFQ not found")

    supplier = db.execute(
        select(Supplier).where(
            Supplier.organization_id == organization_id,
            Supplier.id == payload.supplier_id,
        )
    ).scalar_one_or_none()
    if supplier is None:
        raise ValidationDomainError("Supplier not found in organization")

    quote = SupplierQuotation(
        organization_id=organization_id,
        rfq_id=rfq.id,
        supplier_id=supplier.id,
        quoted_total=payload.quoted_total,
        currency=payload.currency.upper(),
        lead_time_days=payload.lead_time_days,
        validity_date=payload.validity_date,
        notes=payload.notes,
    )
    db.add(quote)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.quotation_submitted",
        entity_type="supplier_quotation",
        entity_id=quote.id,
    )
    db.commit()
    db.refresh(quote)
    return quote


def create_purchase_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: PurchaseOrderCreate,
) -> PurchaseOrder:
    po_num = payload.po_number.strip().upper()
    exists = db.execute(
        select(PurchaseOrder.id).where(
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.po_number == po_num,
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Purchase order number already exists", details={"po_number": po_num})

    supplier = db.execute(
        select(Supplier).where(
            Supplier.organization_id == organization_id,
            Supplier.id == payload.supplier_id,
        )
    ).scalar_one_or_none()
    if supplier is None:
        raise ValidationDomainError("Supplier not found in organization")

    product_ids = [item.product_id for item in payload.items if item.product_id]
    if product_ids:
        valid_products = set(
            db.execute(
                select(Product.id).where(
                    Product.organization_id == organization_id,
                    Product.id.in_(product_ids),
                )
            )
            .scalars()
            .all()
        )
        missing = [pid for pid in product_ids if pid not in valid_products]
        if missing:
            raise ValidationDomainError("One or more products do not belong to organization")

    po_items: list[PurchaseOrderItem] = []
    subtotal = Decimal("0.00")
    for item in payload.items:
        line_total = (Decimal(item.quantity_ordered) * item.unit_price).quantize(Decimal("0.01"))
        subtotal += line_total
        po_items.append(
            PurchaseOrderItem(
                organization_id=organization_id,
                product_id=item.product_id,
                sku_snapshot=item.sku_snapshot.strip().upper(),
                description=item.description.strip(),
                quantity_ordered=item.quantity_ordered,
                unit_price=item.unit_price,
                line_total=line_total,
            )
        )

    total_amount = (subtotal + payload.tax_amount).quantize(Decimal("0.01"))
    po = PurchaseOrder(
        organization_id=organization_id,
        po_number=po_num,
        supplier_id=supplier.id,
        requisition_id=payload.requisition_id,
        quotation_id=payload.quotation_id,
        order_date=payload.order_date,
        expected_delivery_date=payload.expected_delivery_date,
        currency=payload.currency.upper(),
        subtotal=subtotal,
        tax_amount=payload.tax_amount,
        total_amount=total_amount,
        status="pending_approval",
        created_by_user_id=actor.id,
        notes=payload.notes,
        items=po_items,
    )
    db.add(po)
    db.flush()

    if payload.requisition_id:
        req = db.execute(
            select(PurchaseRequisition).where(
                PurchaseRequisition.organization_id == organization_id,
                PurchaseRequisition.id == payload.requisition_id,
            )
        ).scalar_one_or_none()
        if req:
            req.status = "converted"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.po_created",
        entity_type="purchase_order",
        entity_id=po.id,
        details={"po_number": po_num, "total_amount": str(total_amount)},
    )
    db.commit()
    return get_purchase_order(db, organization_id=organization_id, po_id=po.id)


def get_purchase_order(db: Session, *, organization_id: str, po_id: str) -> PurchaseOrder:
    po = db.execute(
        select(PurchaseOrder)
        .where(PurchaseOrder.organization_id == organization_id, PurchaseOrder.id == po_id)
        .options(selectinload(PurchaseOrder.items), selectinload(PurchaseOrder.receipts))
    ).scalar_one_or_none()
    if po is None:
        raise NotFoundError("Purchase order not found")
    return po


def list_purchase_orders(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    status_filter: str | None = None,
    search: str | None = None,
) -> tuple[list[PurchaseOrder], PaginationMeta]:
    stmt = (
        select(PurchaseOrder)
        .where(PurchaseOrder.organization_id == organization_id)
        .options(selectinload(PurchaseOrder.items))
    )
    if status_filter:
        stmt = stmt.where(PurchaseOrder.status == status_filter)
    if search:
        stmt = stmt.where(or_(PurchaseOrder.po_number.ilike(f"%{search.strip()}%")))
    stmt = stmt.order_by(PurchaseOrder.created_at.desc())
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta


def approve_purchase_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    po_id: str,
) -> PurchaseOrder:
    po = get_purchase_order(db, organization_id=organization_id, po_id=po_id)
    if po.status not in {"draft", "pending_approval"}:
        raise ValidationDomainError(f"Purchase order cannot be approved from status '{po.status}'")

    po.status = "approved"
    po.approved_by_user_id = actor.id
    po.approved_at = utc_now()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.po_approved",
        entity_type="purchase_order",
        entity_id=po.id,
        details={"po_number": po.po_number},
    )
    db.commit()
    return get_purchase_order(db, organization_id=organization_id, po_id=po.id)


def receive_purchase_order_goods(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    po_id: str,
    payload: GoodsReceiptCreate,
) -> GoodsReceipt:
    po = get_purchase_order(db, organization_id=organization_id, po_id=po_id)
    if po.status not in {"approved", "ordered", "partially_received"}:
        raise ValidationDomainError(f"Cannot receive goods for PO in status '{po.status}'")

    grn_num = payload.grn_number.strip().upper()
    dup_grn = db.execute(
        select(GoodsReceipt.id).where(
            GoodsReceipt.organization_id == organization_id,
            GoodsReceipt.grn_number == grn_num,
        )
    ).scalar_one_or_none()
    if dup_grn:
        raise ConflictError("Goods receipt number already exists")

    items_by_id = {item.id: item for item in po.items}
    receipt_items: list[GoodsReceiptItem] = []

    for entry in payload.items:
        po_item = items_by_id.get(entry.po_item_id)
        if po_item is None:
            raise ValidationDomainError("PO line item does not belong to this purchase order")
        remaining = po_item.quantity_ordered - po_item.quantity_received
        if entry.quantity_received > remaining:
            raise ValidationDomainError(
                f"Cannot receive {entry.quantity_received} units for {po_item.sku_snapshot}; only {remaining} remaining"
            )
        po_item.quantity_received += entry.quantity_received
        receipt_items.append(
            GoodsReceiptItem(
                organization_id=organization_id,
                po_item_id=po_item.id,
                quantity_received=entry.quantity_received,
                quantity_rejected=entry.quantity_rejected,
            )
        )

    all_received = all(item.quantity_received >= item.quantity_ordered for item in po.items)
    any_received = any(item.quantity_received > 0 for item in po.items)
    if all_received:
        po.status = "received"
    elif any_received:
        po.status = "partially_received"

    grn = GoodsReceipt(
        organization_id=organization_id,
        grn_number=grn_num,
        purchase_order_id=po.id,
        received_by_user_id=actor.id,
        notes=payload.notes,
        items=receipt_items,
    )
    db.add(grn)
    db.flush()

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.goods_received",
        entity_type="goods_receipt",
        entity_id=grn.id,
        details={"po_number": po.po_number, "grn_number": grn_num, "po_status": po.status},
    )
    db.commit()
    db.refresh(grn)
    return grn


def record_purchase_invoice(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: PurchaseInvoiceCreate,
) -> PurchaseInvoice:
    inv_num = payload.invoice_number.strip().upper()
    dup = db.execute(
        select(PurchaseInvoice.id).where(
            PurchaseInvoice.organization_id == organization_id,
            PurchaseInvoice.invoice_number == inv_num,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Invoice number already exists")

    po = get_purchase_order(db, organization_id=organization_id, po_id=payload.purchase_order_id)
    matched_status = "matched" if payload.amount == po.total_amount else "disputed"

    invoice = PurchaseInvoice(
        organization_id=organization_id,
        invoice_number=inv_num,
        purchase_order_id=po.id,
        supplier_id=po.supplier_id,
        invoice_date=payload.invoice_date,
        due_date=payload.due_date,
        amount=payload.amount,
        currency=payload.currency.upper(),
        status=matched_status,
        notes=payload.notes,
    )
    db.add(invoice)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="procurement.invoice_recorded",
        entity_type="purchase_invoice",
        entity_id=invoice.id,
        details={"invoice_number": inv_num, "status": matched_status},
    )
    db.commit()
    db.refresh(invoice)
    return invoice


def get_procurement_summary(db: Session, *, organization_id: str) -> ProcurementSummaryResponse:
    orders = list(
        db.execute(select(PurchaseOrder).where(PurchaseOrder.organization_id == organization_id))
        .scalars()
        .all()
    )
    total_invoiced = db.execute(
        select(func.coalesce(func.sum(PurchaseInvoice.amount), 0)).where(
            PurchaseInvoice.organization_id == organization_id
        )
    ).scalar_one()
    pending_reqs = db.execute(
        select(func.count(PurchaseRequisition.id)).where(
            PurchaseRequisition.organization_id == organization_id,
            PurchaseRequisition.status == "submitted",
        )
    ).scalar_one()

    return ProcurementSummaryResponse(
        total_purchase_orders=len(orders),
        pending_approval_orders=sum(1 for o in orders if o.status == "pending_approval"),
        open_orders=sum(1 for o in orders if o.status in {"approved", "ordered", "partially_received"}),
        received_orders=sum(1 for o in orders if o.status == "received"),
        total_committed_spend=sum((o.total_amount for o in orders if o.status != "cancelled"), Decimal("0.00")),
        total_invoiced_amount=Decimal(str(total_invoiced)),
        pending_requisitions=int(pending_reqs or 0),
    )
