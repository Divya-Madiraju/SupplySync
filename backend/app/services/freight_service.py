"""Service layer for Freight Rates, Cost Calculation, and Transportation Expenses."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.freight import FreightInvoice, FreightRate, TransportationExpense
from app.schemas.freight import (
    FreightAuditReport,
    FreightCostEstimateRequest,
    FreightCostEstimateResponse,
    FreightInvoiceCreate,
    FreightRateCreate,
    TransportationExpenseCreate,
)
from app.services.auth_service import record_audit_event


def create_freight_rate(
    db: Session, *, organization_id: str, actor: User, payload: FreightRateCreate
) -> FreightRate:
    rate = FreightRate(
        organization_id=organization_id,
        transporter_id=payload.transporter_id,
        rate_name=payload.rate_name.strip(),
        origin_region=payload.origin_region.strip(),
        destination_region=payload.destination_region.strip(),
        transport_mode=payload.transport_mode,
        base_fee=payload.base_fee,
        rate_per_km=payload.rate_per_km,
        rate_per_kg=payload.rate_per_kg,
        fuel_surcharge_pct=payload.fuel_surcharge_pct,
        currency=payload.currency.upper(),
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
    )
    db.add(rate)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="freight.rate_created",
        entity_type="freight_rate",
        entity_id=rate.id,
    )
    db.commit()
    db.refresh(rate)
    return rate


def list_freight_rates(db: Session, *, organization_id: str) -> list[FreightRate]:
    return list(
        db.execute(
            select(FreightRate)
            .where(FreightRate.organization_id == organization_id)
            .order_by(FreightRate.created_at.desc())
        )
        .scalars()
        .all()
    )


def estimate_freight_cost(
    db: Session, *, organization_id: str, payload: FreightCostEstimateRequest
) -> FreightCostEstimateResponse:
    base_fee = Decimal("0.00")
    rate_per_km = payload.fallback_rate_per_km
    rate_per_kg = Decimal("0.00")
    fuel_pct = Decimal("0.00")
    currency = "USD"
    rate_label = "Default Fallback Rate"

    if payload.freight_rate_id:
        rate = db.execute(
            select(FreightRate).where(
                FreightRate.organization_id == organization_id,
                FreightRate.id == payload.freight_rate_id,
            )
        ).scalar_one_or_none()
        if rate is None:
            raise NotFoundError("Freight rate card not found")
        base_fee = rate.base_fee
        rate_per_km = rate.rate_per_km
        rate_per_kg = rate.rate_per_kg
        fuel_pct = rate.fuel_surcharge_pct
        currency = rate.currency
        rate_label = rate.rate_name

    dist_charge = (payload.distance_km * rate_per_km).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    weight_charge = (payload.weight_kg * rate_per_kg).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    freight_sub = base_fee + dist_charge + weight_charge
    fuel_surcharge = (freight_sub * (fuel_pct / Decimal("100"))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    extras = (payload.toll_amount + payload.additional_charges).quantize(Decimal("0.01"))
    total = (freight_sub + fuel_surcharge + extras).quantize(Decimal("0.01"))
    cost_per_km = (total / payload.distance_km).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return FreightCostEstimateResponse(
        base_fee=base_fee,
        distance_charge=dist_charge,
        weight_charge=weight_charge,
        fuel_surcharge=fuel_surcharge,
        toll_and_extras=extras,
        estimated_total_cost=total,
        cost_per_km=cost_per_km,
        currency=currency,
        rate_applied=rate_label,
    )


def record_transportation_expense(
    db: Session, *, organization_id: str, actor: User, payload: TransportationExpenseCreate
) -> TransportationExpense:
    exp = TransportationExpense(
        organization_id=organization_id,
        shipment_id=payload.shipment_id,
        vehicle_id=payload.vehicle_id,
        expense_type=payload.expense_type,
        expense_date=payload.expense_date,
        amount=payload.amount,
        currency=payload.currency.upper(),
        distance_km=payload.distance_km,
        notes=payload.notes,
    )
    db.add(exp)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="freight.expense_recorded",
        entity_type="transportation_expense",
        entity_id=exp.id,
        details={"type": exp.expense_type, "amount": str(exp.amount)},
    )
    db.commit()
    db.refresh(exp)
    return exp


def list_transportation_expenses(db: Session, *, organization_id: str) -> list[TransportationExpense]:
    return list(
        db.execute(
            select(TransportationExpense)
            .where(TransportationExpense.organization_id == organization_id)
            .order_by(TransportationExpense.expense_date.desc())
        )
        .scalars()
        .all()
    )


def create_freight_invoice(
    db: Session, *, organization_id: str, actor: User, payload: FreightInvoiceCreate
) -> FreightInvoice:
    num = payload.invoice_number.strip().upper()
    dup = db.execute(
        select(FreightInvoice.id).where(
            FreightInvoice.organization_id == organization_id,
            FreightInvoice.invoice_number == num,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Freight invoice number already exists")

    variance = (payload.billed_amount - payload.estimated_amount).quantize(Decimal("0.01"))
    # Flag disputed if billed exceeds estimate by >5% or >$25
    threshold = max(Decimal("25.00"), payload.estimated_amount * Decimal("0.05"))
    audit_status = "disputed" if variance > threshold else "approved"

    inv = FreightInvoice(
        organization_id=organization_id,
        invoice_number=num,
        transporter_id=payload.transporter_id,
        shipment_id=payload.shipment_id,
        invoice_date=payload.invoice_date,
        due_date=payload.due_date,
        estimated_amount=payload.estimated_amount,
        billed_amount=payload.billed_amount,
        variance_amount=variance,
        currency=payload.currency.upper(),
        audit_status=audit_status,
        notes=payload.notes,
    )
    db.add(inv)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="freight.invoice_audited",
        entity_type="freight_invoice",
        entity_id=inv.id,
        details={"invoice_number": num, "audit_status": audit_status, "variance": str(variance)},
    )
    db.commit()
    db.refresh(inv)
    return inv


def list_freight_invoices(db: Session, *, organization_id: str) -> list[FreightInvoice]:
    return list(
        db.execute(
            select(FreightInvoice)
            .where(FreightInvoice.organization_id == organization_id)
            .order_by(FreightInvoice.invoice_date.desc())
        )
        .scalars()
        .all()
    )


def pay_freight_invoice(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    invoice_id: str,
    payment_reference: str,
) -> FreightInvoice:
    inv = db.execute(
        select(FreightInvoice).where(
            FreightInvoice.organization_id == organization_id,
            FreightInvoice.id == invoice_id,
        )
    ).scalar_one_or_none()
    if inv is None:
        raise NotFoundError("Freight invoice not found")
    if inv.audit_status == "disputed":
        raise ValidationDomainError("Cannot pay a disputed freight invoice prior to resolution")

    inv.audit_status = "paid"
    inv.payment_reference = payment_reference.strip()
    inv.paid_at = utc_now()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="freight.invoice_paid",
        entity_type="freight_invoice",
        entity_id=inv.id,
        details={"payment_reference": inv.payment_reference},
    )
    db.commit()
    db.refresh(inv)
    return inv


def get_freight_audit_report(db: Session, *, organization_id: str) -> FreightAuditReport:
    invoices = list_freight_invoices(db, organization_id=organization_id)
    expenses = list_transportation_expenses(db, organization_id=organization_id)
    return FreightAuditReport(
        total_invoices=len(invoices),
        approved_count=sum(1 for i in invoices if i.audit_status == "approved"),
        disputed_count=sum(1 for i in invoices if i.audit_status == "disputed"),
        paid_count=sum(1 for i in invoices if i.audit_status == "paid"),
        total_estimated_amount=sum((i.estimated_amount for i in invoices), Decimal("0.00")),
        total_billed_amount=sum((i.billed_amount for i in invoices), Decimal("0.00")),
        total_variance_amount=sum((i.variance_amount for i in invoices), Decimal("0.00")),
        total_expenses_amount=sum((e.amount for e in expenses), Decimal("0.00")),
    )
