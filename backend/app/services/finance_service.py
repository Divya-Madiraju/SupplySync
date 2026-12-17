"""Service layer for Supply Chain Financial Management (Payables, Payments, Schedules)."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.finance import InvoiceReconciliation, PaymentSchedule, VendorPayment
from app.models.freight import FreightInvoice
from app.models.procurement import GoodsReceipt, PurchaseInvoice, PurchaseOrder
from app.models.supplier import Supplier
from app.schemas.finance import (
    CostVarianceSummaryResponse,
    PayablesSummaryResponse,
    PaymentExecuteRequest,
    PaymentScheduleCreate,
    VendorPaymentCreate,
)
from app.services.auth_service import record_audit_event


def _validate_finance_refs(
    db: Session,
    *,
    organization_id: str,
    supplier_id: str | None,
    purchase_invoice_id: str | None,
    freight_invoice_id: str | None,
) -> None:
    if supplier_id:
        sup = db.execute(
            select(Supplier).where(Supplier.organization_id == organization_id, Supplier.id == supplier_id)
        ).scalar_one_or_none()
        if sup is None:
            raise NotFoundError("Supplier not found", details={"supplier_id": supplier_id})
    if purchase_invoice_id:
        pinv = db.execute(
            select(PurchaseInvoice).where(
                PurchaseInvoice.organization_id == organization_id,
                PurchaseInvoice.id == purchase_invoice_id,
            )
        ).scalar_one_or_none()
        if pinv is None:
            raise NotFoundError(
                "Purchase invoice not found", details={"purchase_invoice_id": purchase_invoice_id}
            )
    if freight_invoice_id:
        finv = db.execute(
            select(FreightInvoice).where(
                FreightInvoice.organization_id == organization_id,
                FreightInvoice.id == freight_invoice_id,
            )
        ).scalar_one_or_none()
        if finv is None:
            raise NotFoundError(
                "Freight invoice not found", details={"freight_invoice_id": freight_invoice_id}
            )


def get_payables_summary(db: Session, *, organization_id: str) -> PayablesSummaryResponse:
    p_invs = (
        db.execute(
            select(PurchaseInvoice).where(
                PurchaseInvoice.organization_id == organization_id,
                PurchaseInvoice.status != "paid",
            )
        )
        .scalars()
        .all()
    )
    f_invs = (
        db.execute(
            select(FreightInvoice).where(
                FreightInvoice.organization_id == organization_id,
                FreightInvoice.paid_at.is_(None),
            )
        )
        .scalars()
        .all()
    )
    payments = (
        db.execute(select(VendorPayment).where(VendorPayment.organization_id == organization_id))
        .scalars()
        .all()
    )

    p_amt = sum((i.amount for i in p_invs), Decimal("0.00"))
    f_amt = sum((i.billed_amount for i in f_invs), Decimal("0.00"))
    pending_p = [p for p in payments if p.status in ("scheduled", "pending_approval", "approved")]
    paid_p = [p for p in payments if p.status == "paid"]

    return PayablesSummaryResponse(
        outstanding_purchase_invoices=len(p_invs),
        outstanding_purchase_amount=p_amt,
        outstanding_freight_invoices=len(f_invs),
        outstanding_freight_amount=f_amt,
        pending_payments_count=len(pending_p),
        pending_payments_amount=sum((p.amount for p in pending_p), Decimal("0.00")),
        paid_payments_total=sum((p.amount for p in paid_p), Decimal("0.00")),
        total_outstanding_payables=p_amt + f_amt,
    )


def list_vendor_payments(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    status_filter: str | None = None,
) -> tuple[list[VendorPayment], PaginationMeta]:
    stmt = select(VendorPayment).where(VendorPayment.organization_id == organization_id)
    if status_filter:
        stmt = stmt.where(VendorPayment.status == status_filter)
    stmt = stmt.order_by(VendorPayment.scheduled_date.desc(), VendorPayment.created_at.desc())
    return paginate_select(db, stmt, pagination)


def create_vendor_payment(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: VendorPaymentCreate,
) -> VendorPayment:
    _validate_finance_refs(
        db,
        organization_id=organization_id,
        supplier_id=payload.supplier_id,
        purchase_invoice_id=payload.purchase_invoice_id,
        freight_invoice_id=payload.freight_invoice_id,
    )
    payment = VendorPayment(
        organization_id=organization_id,
        payment_number=f"PAY-{uuid4().hex[:8].upper()}",
        supplier_id=payload.supplier_id,
        purchase_invoice_id=payload.purchase_invoice_id,
        freight_invoice_id=payload.freight_invoice_id,
        amount=payload.amount,
        currency=payload.currency.upper(),
        payment_method=payload.payment_method,
        scheduled_date=payload.scheduled_date,
        status="pending_approval",
        notes=payload.notes,
    )
    db.add(payment)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="finance.payment_created",
        entity_type="vendor_payment",
        entity_id=payment.id,
    )
    db.commit()
    db.refresh(payment)
    return payment


def list_payment_schedules(
    db: Session, *, organization_id: str
) -> list[PaymentSchedule]:
    return (
        db.execute(
            select(PaymentSchedule)
            .where(PaymentSchedule.organization_id == organization_id)
            .order_by(PaymentSchedule.next_due_date.asc())
        )
        .scalars()
        .all()
    )


def create_payment_schedule(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: PaymentScheduleCreate,
) -> PaymentSchedule:
    _validate_finance_refs(
        db,
        organization_id=organization_id,
        supplier_id=payload.supplier_id,
        purchase_invoice_id=payload.purchase_invoice_id,
        freight_invoice_id=payload.freight_invoice_id,
    )
    sched = PaymentSchedule(
        organization_id=organization_id,
        schedule_name=payload.schedule_name,
        supplier_id=payload.supplier_id,
        purchase_invoice_id=payload.purchase_invoice_id,
        freight_invoice_id=payload.freight_invoice_id,
        total_amount=payload.total_amount,
        installment_count=payload.installment_count,
        frequency=payload.frequency,
        next_due_date=payload.next_due_date,
        currency=payload.currency.upper(),
        status="active",
        notes=payload.notes,
    )
    db.add(sched)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="finance.schedule_created",
        entity_type="payment_schedule",
        entity_id=sched.id,
    )
    db.commit()
    db.refresh(sched)
    return sched


def _get_vendor_payment(
    db: Session, *, organization_id: str, payment_id: str
) -> VendorPayment:
    payment = db.execute(
        select(VendorPayment).where(
            VendorPayment.organization_id == organization_id,
            VendorPayment.id == payment_id,
        )
    ).scalar_one_or_none()
    if payment is None:
        raise NotFoundError("Vendor payment not found", details={"payment_id": payment_id})
    return payment


def approve_vendor_payment(
    db: Session, *, organization_id: str, actor: User, payment_id: str
) -> VendorPayment:
    payment = _get_vendor_payment(db, organization_id=organization_id, payment_id=payment_id)
    if payment.status not in ("scheduled", "pending_approval"):
        raise ValidationDomainError(
            "Only scheduled or pending payments can be approved",
            details={"status": payment.status},
        )
    payment.status = "approved"
    payment.approved_by_user_id = actor.id
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="finance.payment_approved",
        entity_type="vendor_payment",
        entity_id=payment.id,
    )
    db.commit()
    db.refresh(payment)
    return payment


def execute_vendor_payment(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payment_id: str,
    payload: PaymentExecuteRequest | None = None,
) -> VendorPayment:
    payment = _get_vendor_payment(db, organization_id=organization_id, payment_id=payment_id)
    if payment.status != "approved":
        raise ValidationDomainError(
            "Payment must be approved before execution",
            details={"status": payment.status},
        )
    payment.status = "paid"
    payment.paid_at = utc_now()
    payment.reference_code = (
        payload.reference_code if payload and payload.reference_code else f"CLR-{uuid4().hex[:8].upper()}"
    )
    if payload and payload.notes:
        payment.notes = f"{payment.notes or ''}\n{payload.notes}".strip()

    db.flush()

    if payment.purchase_invoice_id:
        paid_sum = db.execute(
            select(func.coalesce(func.sum(VendorPayment.amount), Decimal("0.00"))).where(
                VendorPayment.organization_id == organization_id,
                VendorPayment.purchase_invoice_id == payment.purchase_invoice_id,
                VendorPayment.status == "paid",
            )
        ).scalar_one()
        pinv = db.execute(
            select(PurchaseInvoice).where(PurchaseInvoice.id == payment.purchase_invoice_id)
        ).scalar_one_or_none()
        if pinv and Decimal(str(paid_sum)) >= pinv.amount:
            pinv.status = "paid"

    if payment.freight_invoice_id:
        paid_f = db.execute(
            select(func.coalesce(func.sum(VendorPayment.amount), Decimal("0.00"))).where(
                VendorPayment.organization_id == organization_id,
                VendorPayment.freight_invoice_id == payment.freight_invoice_id,
                VendorPayment.status == "paid",
            )
        ).scalar_one()
        finv = db.execute(
            select(FreightInvoice).where(FreightInvoice.id == payment.freight_invoice_id)
        ).scalar_one_or_none()
        if finv and Decimal(str(paid_f)) >= finv.billed_amount:
            finv.paid_at = utc_now()
            finv.payment_reference = payment.reference_code

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="finance.payment_executed",
        entity_type="vendor_payment",
        entity_id=payment.id,
    )
    db.commit()
    db.refresh(payment)
    return payment


def cancel_vendor_payment(
    db: Session, *, organization_id: str, actor: User, payment_id: str
) -> VendorPayment:
    payment = _get_vendor_payment(db, organization_id=organization_id, payment_id=payment_id)
    if payment.status == "paid":
        raise ValidationDomainError("Paid payments cannot be cancelled", details={"status": payment.status})
    payment.status = "cancelled"
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="finance.payment_cancelled",
        entity_type="vendor_payment",
        entity_id=payment.id,
    )
    db.commit()
    db.refresh(payment)
    return payment


def list_reconciliations(
    db: Session, *, organization_id: str
) -> list[InvoiceReconciliation]:
    return (
        db.execute(
            select(InvoiceReconciliation)
            .where(InvoiceReconciliation.organization_id == organization_id)
            .order_by(InvoiceReconciliation.reconciled_at.desc())
        )
        .scalars()
        .all()
    )


def reconcile_purchase_invoice(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    purchase_invoice_id: str,
    notes: str | None = None,
) -> InvoiceReconciliation:
    pinv = db.execute(
        select(PurchaseInvoice).where(
            PurchaseInvoice.organization_id == organization_id,
            PurchaseInvoice.id == purchase_invoice_id,
        )
    ).scalar_one_or_none()
    if pinv is None:
        raise NotFoundError(
            "Purchase invoice not found", details={"purchase_invoice_id": purchase_invoice_id}
        )

    po = (
        db.execute(
            select(PurchaseOrder)
            .where(PurchaseOrder.id == pinv.purchase_order_id)
            .options(
                selectinload(PurchaseOrder.items),
                selectinload(PurchaseOrder.receipts).selectinload(GoodsReceipt.items),
            )
        )
        .scalar_one()
    )
    grn_id = po.receipts[-1].id if po.receipts else None

    if po.receipts:
        price_map = {item.id: item.unit_price for item in po.items}
        received_subtotal = Decimal("0.00")
        for grn in po.receipts:
            for gitem in grn.items:
                received_subtotal += Decimal(gitem.quantity_received) * price_map.get(
                    gitem.po_item_id, Decimal("0.00")
                )
        expected = (received_subtotal + (po.tax_amount or Decimal("0.00"))).quantize(Decimal("0.01"))
    else:
        expected = po.total_amount

    variance = (pinv.amount - expected).quantize(Decimal("0.01"))
    match_status = "matched" if abs(variance) <= Decimal("0.01") else "variance_detected"
    if pinv.status != "paid":
        pinv.status = "matched" if match_status == "matched" else "disputed"

    recon = InvoiceReconciliation(
        organization_id=organization_id,
        reconciliation_type="purchase_3way",
        purchase_invoice_id=pinv.id,
        purchase_order_id=po.id,
        goods_receipt_id=grn_id,
        expected_amount=expected,
        invoiced_amount=pinv.amount,
        variance_amount=variance,
        match_status=match_status,
        reconciled_by_user_id=actor.id,
        notes=notes,
    )
    db.add(recon)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="finance.purchase_reconciled",
        entity_type="invoice_reconciliation",
        entity_id=recon.id,
    )
    db.commit()
    db.refresh(recon)
    return recon


def reconcile_freight_invoice(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    freight_invoice_id: str,
    notes: str | None = None,
) -> InvoiceReconciliation:
    finv = db.execute(
        select(FreightInvoice).where(
            FreightInvoice.organization_id == organization_id,
            FreightInvoice.id == freight_invoice_id,
        )
    ).scalar_one_or_none()
    if finv is None:
        raise NotFoundError(
            "Freight invoice not found", details={"freight_invoice_id": freight_invoice_id}
        )

    variance = (finv.billed_amount - finv.estimated_amount).quantize(Decimal("0.01"))
    match_status = "matched" if abs(variance) <= Decimal("0.01") else "variance_detected"
    finv.audit_status = "approved" if match_status == "matched" else "disputed"

    recon = InvoiceReconciliation(
        organization_id=organization_id,
        reconciliation_type="freight_audit",
        freight_invoice_id=finv.id,
        expected_amount=finv.estimated_amount,
        invoiced_amount=finv.billed_amount,
        variance_amount=variance,
        match_status=match_status,
        reconciled_by_user_id=actor.id,
        notes=notes,
    )
    db.add(recon)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="finance.freight_reconciled",
        entity_type="invoice_reconciliation",
        entity_id=recon.id,
    )
    db.commit()
    db.refresh(recon)
    return recon


def get_cost_variance_summary(
    db: Session, *, organization_id: str
) -> CostVarianceSummaryResponse:
    rows = list_reconciliations(db, organization_id=organization_id)
    matched = sum(1 for r in rows if r.match_status == "matched")
    return CostVarianceSummaryResponse(
        total_reconciliations=len(rows),
        matched_count=matched,
        variance_count=len(rows) - matched,
        total_expected_amount=sum((r.expected_amount for r in rows), Decimal("0.00")),
        total_invoiced_amount=sum((r.invoiced_amount for r in rows), Decimal("0.00")),
        net_variance_amount=sum((r.variance_amount for r in rows), Decimal("0.00")),
    )
