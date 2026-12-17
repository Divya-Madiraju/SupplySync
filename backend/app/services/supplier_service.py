"""Business logic for Supplier Management, onboarding, contracts, and performance scoring."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.supplier import (
    Supplier,
    SupplierContact,
    SupplierContract,
    SupplierPerformanceRecord,
)
from app.schemas.supplier import (
    SupplierComparisonItem,
    SupplierContactCreate,
    SupplierContractCreate,
    SupplierCreate,
    SupplierPerformanceCreate,
    SupplierUpdate,
)
from app.services.auth_service import record_audit_event


def compute_composite_supplier_score(payload: SupplierPerformanceCreate) -> Decimal:
    """Calculate explainable weighted supplier performance score (0-100)."""
    quality_score = max(Decimal("0"), Decimal("100") - (payload.defect_rate_pct * Decimal("5")))
    score = (
        payload.on_time_delivery_pct * Decimal("0.35")
        + payload.fulfillment_rate_pct * Decimal("0.25")
        + quality_score * Decimal("0.20")
        + payload.responsiveness_score * Decimal("0.10")
        + payload.cost_competitiveness_score * Decimal("0.10")
    )
    return score.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def create_supplier(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: SupplierCreate,
) -> Supplier:
    code = payload.code.strip().upper()
    exists = db.execute(
        select(Supplier.id).where(Supplier.organization_id == organization_id, Supplier.code == code)
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Supplier code already exists", details={"code": code})

    supplier = Supplier(
        organization_id=organization_id,
        code=code,
        name=payload.name.strip(),
        category=payload.category.strip(),
        tier=payload.tier,
        country=payload.country.strip(),
        city=payload.city,
        tax_id=payload.tax_id,
        payment_terms=payload.payment_terms.upper(),
        currency=payload.currency.upper(),
        risk_level=payload.risk_level,
        compliance_status=payload.compliance_status,
        notes=payload.notes,
    )
    db.add(supplier)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="supplier.created",
        entity_type="supplier",
        entity_id=supplier.id,
        details={"code": supplier.code, "name": supplier.name},
    )
    db.commit()
    db.refresh(supplier)
    return supplier


def list_suppliers(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    search: str | None = None,
    risk_level: str | None = None,
    onboarding_status: str | None = None,
) -> tuple[list[Supplier], PaginationMeta]:
    stmt = select(Supplier).where(Supplier.organization_id == organization_id)
    if risk_level:
        stmt = stmt.where(Supplier.risk_level == risk_level)
    if onboarding_status:
        stmt = stmt.where(Supplier.onboarding_status == onboarding_status)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Supplier.code.ilike(pattern), Supplier.name.ilike(pattern)))
    stmt = stmt.order_by(Supplier.created_at.desc())
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta


def get_supplier(
    db: Session,
    *,
    organization_id: str,
    supplier_id: str,
    include_relations: bool = False,
) -> Supplier:
    stmt = select(Supplier).where(
        Supplier.organization_id == organization_id,
        Supplier.id == supplier_id,
    )
    if include_relations:
        stmt = stmt.options(
            selectinload(Supplier.contacts),
            selectinload(Supplier.contracts),
            selectinload(Supplier.performance_records),
        )
    supplier = db.execute(stmt).scalar_one_or_none()
    if supplier is None:
        raise NotFoundError("Supplier not found")
    return supplier


def update_supplier(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    supplier_id: str,
    payload: SupplierUpdate,
) -> Supplier:
    supplier = get_supplier(db, organization_id=organization_id, supplier_id=supplier_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="supplier.updated",
        entity_type="supplier",
        entity_id=supplier.id,
    )
    db.commit()
    db.refresh(supplier)
    return supplier


def verify_supplier_onboarding(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    supplier_id: str,
) -> Supplier:
    supplier = get_supplier(db, organization_id=organization_id, supplier_id=supplier_id)
    if supplier.compliance_status == "non_compliant":
        raise ValidationDomainError("Cannot verify a non-compliant supplier")

    supplier.onboarding_status = "approved"
    supplier.verification_status = "verified"
    supplier.verified_at = utc_now()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="supplier.verified",
        entity_type="supplier",
        entity_id=supplier.id,
    )
    db.commit()
    db.refresh(supplier)
    return supplier


def add_supplier_contact(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    supplier_id: str,
    payload: SupplierContactCreate,
) -> SupplierContact:
    supplier = get_supplier(db, organization_id=organization_id, supplier_id=supplier_id)
    contact = SupplierContact(
        organization_id=organization_id,
        supplier_id=supplier.id,
        full_name=payload.full_name.strip(),
        role_title=payload.role_title,
        email=payload.email.lower().strip(),
        phone=payload.phone,
        is_primary=payload.is_primary,
    )
    db.add(contact)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="supplier.contact_added",
        entity_type="supplier",
        entity_id=supplier.id,
        details={"email": contact.email},
    )
    db.commit()
    db.refresh(contact)
    return contact


def add_supplier_contract(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    supplier_id: str,
    payload: SupplierContractCreate,
) -> SupplierContract:
    supplier = get_supplier(db, organization_id=organization_id, supplier_id=supplier_id)
    if payload.end_date < payload.start_date:
        raise ValidationDomainError("Contract end_date must be on or after start_date")

    contract_num = payload.contract_number.strip().upper()
    exists = db.execute(
        select(SupplierContract.id).where(
            SupplierContract.organization_id == organization_id,
            SupplierContract.contract_number == contract_num,
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Contract number already exists", details={"contract_number": contract_num})

    contract = SupplierContract(
        organization_id=organization_id,
        supplier_id=supplier.id,
        contract_number=contract_num,
        title=payload.title.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        contract_value=payload.contract_value,
        currency=payload.currency.upper(),
        sla_on_time_target_pct=payload.sla_on_time_target_pct,
        terms_summary=payload.terms_summary,
    )
    db.add(contract)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="supplier.contract_added",
        entity_type="supplier_contract",
        entity_id=contract.id,
        details={"contract_number": contract_num},
    )
    db.commit()
    db.refresh(contract)
    return contract


def record_supplier_performance(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    supplier_id: str,
    payload: SupplierPerformanceCreate,
) -> SupplierPerformanceRecord:
    supplier = get_supplier(db, organization_id=organization_id, supplier_id=supplier_id)
    composite = compute_composite_supplier_score(payload)
    record = SupplierPerformanceRecord(
        organization_id=organization_id,
        supplier_id=supplier.id,
        evaluation_period=payload.evaluation_period.strip(),
        on_time_delivery_pct=payload.on_time_delivery_pct,
        defect_rate_pct=payload.defect_rate_pct,
        fulfillment_rate_pct=payload.fulfillment_rate_pct,
        avg_delay_days=payload.avg_delay_days,
        responsiveness_score=payload.responsiveness_score,
        cost_competitiveness_score=payload.cost_competitiveness_score,
        composite_score=composite,
        notes=payload.notes,
    )
    db.add(record)
    db.flush()

    # Recompute supplier's overall rating from all recorded evaluations
    all_scores = list(
        db.execute(
            select(SupplierPerformanceRecord.composite_score).where(
                SupplierPerformanceRecord.organization_id == organization_id,
                SupplierPerformanceRecord.supplier_id == supplier.id,
            )
        )
        .scalars()
        .all()
    )
    avg_rating = (sum(all_scores) / Decimal(len(all_scores))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    supplier.overall_rating = avg_rating

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="supplier.performance_recorded",
        entity_type="supplier",
        entity_id=supplier.id,
        details={"period": record.evaluation_period, "composite_score": str(composite)},
    )
    db.commit()
    db.refresh(record)
    return record


def compare_suppliers(
    db: Session,
    *,
    organization_id: str,
    supplier_ids: list[str],
) -> list[SupplierComparisonItem]:
    if not supplier_ids:
        return []
    suppliers = (
        db.execute(
            select(Supplier)
            .where(Supplier.organization_id == organization_id, Supplier.id.in_(supplier_ids))
            .options(selectinload(Supplier.contracts), selectinload(Supplier.performance_records))
        )
        .scalars()
        .all()
    )
    results: list[SupplierComparisonItem] = []
    for s in suppliers:
        sorted_perf = sorted(s.performance_records, key=lambda r: r.created_at, reverse=True)
        latest = sorted_perf[0] if sorted_perf else None
        results.append(
            SupplierComparisonItem(
                supplier_id=s.id,
                code=s.code,
                name=s.name,
                tier=s.tier,
                risk_level=s.risk_level,
                overall_rating=s.overall_rating,
                active_contracts=sum(1 for c in s.contracts if c.status == "active"),
                latest_on_time_pct=latest.on_time_delivery_pct if latest else None,
                latest_defect_rate_pct=latest.defect_rate_pct if latest else None,
            )
        )
    return results
