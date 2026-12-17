"""Service layer for Contract Lifecycle Management extending SupplierContract."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.contract import (
    ContractAuditEvent,
    ContractDocument,
    ContractSLA,
    ContractSLAMetric,
    ContractVersion,
)
from app.models.supplier import Supplier, SupplierContract
from app.schemas.contract import (
    ContractCreate,
    ContractDocumentCreate,
    ContractExpiryAlert,
    ContractPerformanceSummary,
    ContractRenewRequest,
    ContractSLACreate,
    ContractSLAMetricCreate,
    ContractUpdate,
    ContractVersionCreate,
)
from app.services.auth_service import record_audit_event


def _record_contract_event(
    db: Session,
    *,
    organization_id: str,
    contract_id: str,
    actor_user_id: str | None,
    event_type: str,
    summary: str,
) -> ContractAuditEvent:
    ev = ContractAuditEvent(
        organization_id=organization_id,
        contract_id=contract_id,
        event_type=event_type,
        actor_user_id=actor_user_id,
        summary=summary,
    )
    db.add(ev)
    return ev


def _derive_contract_risk(
    *,
    end_date: date,
    contract_value: float,
    sla_target: float,
    explicit_risk: str,
) -> str:
    """Derive risk tier if dates or high value warrant escalation."""
    days_left = (end_date - date.today()).days
    if days_left < 0:
        return "critical"
    if days_left <= 15 or contract_value >= 500000 or sla_target >= 99:
        if explicit_risk == "low":
            return "medium"
    return explicit_risk


def list_contracts(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    search: str | None = None,
    status_filter: str | None = None,
    approval_status: str | None = None,
    category: str | None = None,
    supplier_id: str | None = None,
) -> tuple[list[SupplierContract], PaginationMeta]:
    stmt = select(SupplierContract).where(SupplierContract.organization_id == organization_id)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                SupplierContract.contract_number.ilike(term),
                SupplierContract.title.ilike(term),
            )
        )
    if status_filter:
        stmt = stmt.where(SupplierContract.status == status_filter)
    if approval_status:
        stmt = stmt.where(SupplierContract.approval_status == approval_status)
    if category:
        stmt = stmt.where(SupplierContract.category == category)
    if supplier_id:
        stmt = stmt.where(SupplierContract.supplier_id == supplier_id)
    stmt = stmt.order_by(SupplierContract.created_at.desc())
    return paginate_select(db, stmt, pagination)


def get_contract(
    db: Session,
    *,
    organization_id: str,
    contract_id: str,
    include_relations: bool = False,
) -> SupplierContract:
    stmt = select(SupplierContract).where(
        SupplierContract.id == contract_id,
        SupplierContract.organization_id == organization_id,
    )
    if include_relations:
        stmt = stmt.options(
            selectinload(SupplierContract.versions),
            selectinload(SupplierContract.documents),
            selectinload(SupplierContract.audit_events),
            selectinload(SupplierContract.slas),
            selectinload(SupplierContract.sla_metrics),
        )
    contract = db.execute(stmt).scalar_one_or_none()
    if contract is None:
        raise NotFoundError("Contract not found", details={"contract_id": contract_id})
    return contract


def create_contract(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ContractCreate,
) -> SupplierContract:
    if payload.end_date <= payload.start_date:
        raise ValidationDomainError("Contract end_date must be after start_date")

    supplier = db.execute(
        select(Supplier).where(
            Supplier.id == payload.supplier_id,
            Supplier.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if supplier is None:
        raise NotFoundError("Supplier not found", details={"supplier_id": payload.supplier_id})

    dup = db.execute(
        select(SupplierContract.id).where(
            SupplierContract.organization_id == organization_id,
            SupplierContract.contract_number == payload.contract_number.strip().upper(),
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError(
            "Contract number already exists", details={"contract_number": payload.contract_number}
        )

    risk_level = _derive_contract_risk(
        end_date=payload.end_date,
        contract_value=float(payload.contract_value),
        sla_target=float(payload.sla_on_time_target_pct),
        explicit_risk=payload.risk_level,
    )

    contract = SupplierContract(
        organization_id=organization_id,
        supplier_id=supplier.id,
        contract_number=payload.contract_number.strip().upper(),
        title=payload.title.strip(),
        category=payload.category,
        version_number=1,
        start_date=payload.start_date,
        end_date=payload.end_date,
        contract_value=payload.contract_value,
        currency=payload.currency.upper(),
        sla_on_time_target_pct=payload.sla_on_time_target_pct,
        status="draft",
        approval_status="draft",
        renewal_notice_days=payload.renewal_notice_days,
        auto_renew=payload.auto_renew,
        risk_level=risk_level,
        terms_summary=payload.terms_summary,
    )
    db.add(contract)
    db.flush()

    db.add(
        ContractVersion(
            organization_id=organization_id,
            contract_id=contract.id,
            version_number=1,
            change_summary="Initial contract registration",
            terms_text=payload.terms_summary,
            created_by_user_id=actor.id,
        )
    )
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="created",
        summary=f"Contract {contract.contract_number} registered (v1)",
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.created",
        entity_type="supplier_contract",
        entity_id=contract.id,
    )
    db.commit()
    return get_contract(db, organization_id=organization_id, contract_id=contract.id, include_relations=True)


def update_contract(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    payload: ContractUpdate,
) -> SupplierContract:
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(contract, field, value)
    if contract.end_date <= contract.start_date:
        raise ValidationDomainError("Contract end_date must remain after start_date")

    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="updated",
        summary=f"Contract metadata updated by {actor.email}",
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.updated",
        entity_type="supplier_contract",
        entity_id=contract.id,
    )
    db.commit()
    return get_contract(db, organization_id=organization_id, contract_id=contract.id, include_relations=True)


def add_contract_version(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    payload: ContractVersionCreate,
) -> ContractVersion:
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    next_version = contract.version_number + 1
    contract.version_number = next_version
    if payload.terms_text:
        contract.terms_summary = payload.terms_text

    version = ContractVersion(
        organization_id=organization_id,
        contract_id=contract.id,
        version_number=next_version,
        change_summary=payload.change_summary.strip(),
        terms_text=payload.terms_text,
        created_by_user_id=actor.id,
    )
    db.add(version)
    db.flush()
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="version_added",
        summary=f"Version v{next_version}: {payload.change_summary.strip()}",
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.version_created",
        entity_type="supplier_contract",
        entity_id=contract.id,
    )
    db.commit()
    db.refresh(version)
    return version


def add_contract_document(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    payload: ContractDocumentCreate,
) -> ContractDocument:
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    doc = ContractDocument(
        organization_id=organization_id,
        contract_id=contract.id,
        document_type=payload.document_type,
        title=payload.title.strip(),
        file_name=payload.file_name.strip(),
        file_url=payload.file_url,
        checksum_sha256=payload.checksum_sha256,
        uploaded_by_user_id=actor.id,
    )
    db.add(doc)
    db.flush()
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="document_attached",
        summary=f"Document attached: {doc.title} ({doc.file_name})",
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.document_uploaded",
        entity_type="contract_document",
        entity_id=doc.id,
    )
    db.commit()
    db.refresh(doc)
    return doc


def submit_contract_for_approval(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
) -> SupplierContract:
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    if contract.approval_status not in ("draft", "rejected"):
        raise ValidationDomainError(
            "Only draft or rejected contracts can be submitted for approval",
            details={"approval_status": contract.approval_status},
        )
    contract.approval_status = "pending_approval"
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="submitted_for_approval",
        summary=f"Submitted v{contract.version_number} for approval",
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.submitted",
        entity_type="supplier_contract",
        entity_id=contract.id,
    )
    db.commit()
    return get_contract(db, organization_id=organization_id, contract_id=contract.id, include_relations=True)


def approve_contract(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    decision_notes: str | None = None,
) -> SupplierContract:
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    if contract.approval_status != "pending_approval":
        raise ValidationDomainError(
            "Contract must be pending_approval before approval",
            details={"approval_status": contract.approval_status},
        )
    contract.approval_status = "approved"
    contract.status = "active"
    contract.approved_by_user_id = actor.id
    contract.approved_at = utc_now()
    note_suffix = f" ({decision_notes.strip()})" if decision_notes else ""
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="approved",
        summary=f"Approved v{contract.version_number} and activated contract{note_suffix}",
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.approved",
        entity_type="supplier_contract",
        entity_id=contract.id,
    )
    db.commit()
    return get_contract(db, organization_id=organization_id, contract_id=contract.id, include_relations=True)


def reject_contract(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    reason: str,
) -> SupplierContract:
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    if contract.approval_status != "pending_approval":
        raise ValidationDomainError(
            "Only pending_approval contracts can be rejected",
            details={"approval_status": contract.approval_status},
        )
    contract.approval_status = "rejected"
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="rejected",
        summary=f"Rejected v{contract.version_number}: {reason.strip()}",
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.rejected",
        entity_type="supplier_contract",
        entity_id=contract.id,
    )
    db.commit()
    return get_contract(db, organization_id=organization_id, contract_id=contract.id, include_relations=True)


def add_contract_sla(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    payload: ContractSLACreate,
) -> ContractSLA:
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    sla = ContractSLA(
        organization_id=organization_id,
        contract_id=contract.id,
        metric_name=payload.metric_name.strip(),
        metric_type=payload.metric_type,
        target_value=payload.target_value,
        comparator=payload.comparator,
        unit=payload.unit.strip(),
        penalty_clause=payload.penalty_clause,
    )
    db.add(sla)
    db.flush()
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="sla_defined",
        summary=f"Defined SLA: {sla.metric_name} ({sla.comparator} {sla.target_value} {sla.unit})",
    )
    db.commit()
    db.refresh(sla)
    return sla


def record_contract_sla_metric(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    payload: ContractSLAMetricCreate,
) -> ContractSLAMetric:
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    sla = db.execute(
        select(ContractSLA).where(
            ContractSLA.id == payload.sla_id,
            ContractSLA.contract_id == contract.id,
            ContractSLA.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if sla is None:
        raise NotFoundError("Contract SLA definition not found", details={"sla_id": payload.sla_id})

    if sla.comparator == "gte":
        is_breach = payload.observed_value < sla.target_value
    else:
        is_breach = payload.observed_value > sla.target_value

    metric = ContractSLAMetric(
        organization_id=organization_id,
        contract_id=contract.id,
        sla_id=sla.id,
        measurement_period=payload.measurement_period.strip(),
        observed_value=payload.observed_value,
        is_breach=is_breach,
        notes=payload.notes,
        recorded_by_user_id=actor.id,
    )
    db.add(metric)
    db.flush()

    if is_breach:
        if contract.risk_level in ("low", "medium"):
            contract.risk_level = "high"
        _record_contract_event(
            db,
            organization_id=organization_id,
            contract_id=contract.id,
            actor_user_id=actor.id,
            event_type="sla_breach",
            summary=f"SLA breach on {sla.metric_name} ({payload.observed_value} vs target {sla.target_value})",
        )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.sla_measured",
        entity_type="contract_sla_metric",
        entity_id=metric.id,
    )
    db.commit()
    db.refresh(metric)
    return metric


def get_contract_performance(
    db: Session,
    *,
    organization_id: str,
    contract_id: str,
) -> ContractPerformanceSummary:
    contract = get_contract(
        db,
        organization_id=organization_id,
        contract_id=contract_id,
        include_relations=True,
    )
    total_measurements = len(contract.sla_metrics)
    breach_count = sum(1 for m in contract.sla_metrics if m.is_breach)
    compliance_rate = (
        round(((total_measurements - breach_count) / total_measurements) * 100.0, 2)
        if total_measurements > 0
        else 100.0
    )
    return ContractPerformanceSummary(
        contract_id=contract.id,
        contract_number=contract.contract_number,
        total_slas=len(contract.slas),
        total_measurements=total_measurements,
        breach_count=breach_count,
        compliance_rate_pct=compliance_rate,
        risk_level=contract.risk_level,
    )


def list_expiring_contracts(
    db: Session,
    *,
    organization_id: str,
    within_days: int = 60,
) -> list[ContractExpiryAlert]:
    cutoff = date.today() + timedelta(days=within_days)
    rows = (
        db.execute(
            select(SupplierContract)
            .where(
                SupplierContract.organization_id == organization_id,
                SupplierContract.status.in_(("draft", "active", "expiring_soon")),
                SupplierContract.end_date <= cutoff,
            )
            .order_by(SupplierContract.end_date.asc())
        )
        .scalars()
        .all()
    )
    today = date.today()
    return [
        ContractExpiryAlert(
            contract_id=c.id,
            contract_number=c.contract_number,
            title=c.title,
            supplier_id=c.supplier_id,
            end_date=c.end_date,
            days_remaining=(c.end_date - today).days,
            auto_renew=c.auto_renew,
            status=c.status,
        )
        for c in rows
    ]


def renew_contract(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    payload: ContractRenewRequest,
) -> SupplierContract:
    old = get_contract(
        db,
        organization_id=organization_id,
        contract_id=contract_id,
        include_relations=True,
    )
    if payload.new_end_date <= old.end_date:
        raise ValidationDomainError("Renewal end_date must be later than existing contract end_date")

    new_number = (
        payload.new_contract_number.strip().upper()
        if payload.new_contract_number
        else f"{old.contract_number}-R{old.version_number + 1}"
    )
    dup = db.execute(
        select(SupplierContract.id).where(
            SupplierContract.organization_id == organization_id,
            SupplierContract.contract_number == new_number,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Renewal contract number already exists", details={"contract_number": new_number})

    old.status = "renewed"
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=old.id,
        actor_user_id=actor.id,
        event_type="renewed",
        summary=f"Superseded by renewal contract {new_number}",
    )

    renewed = SupplierContract(
        organization_id=organization_id,
        supplier_id=old.supplier_id,
        contract_number=new_number,
        title=old.title,
        category=old.category,
        version_number=1,
        start_date=old.end_date,
        end_date=payload.new_end_date,
        contract_value=payload.new_contract_value if payload.new_contract_value is not None else old.contract_value,
        currency=old.currency,
        sla_on_time_target_pct=old.sla_on_time_target_pct,
        status="active" if old.approval_status == "approved" else "draft",
        approval_status=old.approval_status,
        renewal_notice_days=old.renewal_notice_days,
        auto_renew=old.auto_renew,
        risk_level="low",
        parent_contract_id=old.id,
        terms_summary=payload.renewal_notes or old.terms_summary,
    )
    db.add(renewed)
    db.flush()

    db.add(
        ContractVersion(
            organization_id=organization_id,
            contract_id=renewed.id,
            version_number=1,
            change_summary=f"Renewed from {old.contract_number}",
            terms_text=renewed.terms_summary,
            created_by_user_id=actor.id,
        )
    )
    for sla in old.slas:
        db.add(
            ContractSLA(
                organization_id=organization_id,
                contract_id=renewed.id,
                metric_name=sla.metric_name,
                metric_type=sla.metric_type,
                target_value=sla.target_value,
                comparator=sla.comparator,
                unit=sla.unit,
                penalty_clause=sla.penalty_clause,
            )
        )

    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=renewed.id,
        actor_user_id=actor.id,
        event_type="created",
        summary=f"Created via renewal of {old.contract_number}",
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="contract.renewed",
        entity_type="supplier_contract",
        entity_id=renewed.id,
    )
    db.commit()
    return get_contract(db, organization_id=organization_id, contract_id=renewed.id, include_relations=True)
