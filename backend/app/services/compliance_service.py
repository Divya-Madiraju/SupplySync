"""Service layer for Configurable Compliance Rules, Profiles, and Checklists."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.compliance import (
    ComplianceChecklistRecord,
    ComplianceRule,
    ComplianceViolation,
    RegulatoryDocument,
    SupplierAudit,
    SupplierCertification,
    SupplierComplianceProfile,
)
from app.models.product import Product
from app.models.supplier import Supplier
from app.schemas.compliance import (
    CertificationCreate,
    ComplianceChecklistCreate,
    ComplianceDashboardSummary,
    ComplianceProfileCreate,
    ComplianceRuleCreate,
    ComplianceViolationCreate,
    ComplianceViolationUpdate,
    ExpiringCertificationAlert,
    RegulatoryDocumentCreate,
    SupplierAuditCreate,
    SupplierAuditUpdate,
)
from app.services.auth_service import record_audit_event


def list_compliance_rules(
    db: Session,
    *,
    organization_id: str,
    jurisdiction: str | None = None,
) -> list[ComplianceRule]:
    stmt = select(ComplianceRule).where(ComplianceRule.organization_id == organization_id)
    if jurisdiction:
        stmt = stmt.where(ComplianceRule.jurisdiction == jurisdiction)
    return db.execute(stmt.order_by(ComplianceRule.rule_code.asc())).scalars().all()


def create_compliance_rule(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ComplianceRuleCreate,
) -> ComplianceRule:
    code = payload.rule_code.strip().upper()
    dup = db.execute(
        select(ComplianceRule.id).where(
            ComplianceRule.organization_id == organization_id,
            ComplianceRule.rule_code == code,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Compliance rule code already exists", details={"rule_code": code})

    rule = ComplianceRule(
        organization_id=organization_id,
        rule_code=code,
        title=payload.title.strip(),
        jurisdiction=payload.jurisdiction.strip().upper(),
        category=payload.category,
        severity=payload.severity,
        description=payload.description,
    )
    db.add(rule)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.rule_created",
        entity_type="compliance_rule",
        entity_id=rule.id,
    )
    db.commit()
    db.refresh(rule)
    return rule


def list_compliance_profiles(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    compliance_status: str | None = None,
) -> tuple[list[SupplierComplianceProfile], PaginationMeta]:
    stmt = (
        select(SupplierComplianceProfile)
        .where(SupplierComplianceProfile.organization_id == organization_id)
        .options(selectinload(SupplierComplianceProfile.checklists))
    )
    if compliance_status:
        stmt = stmt.where(SupplierComplianceProfile.compliance_status == compliance_status)
    stmt = stmt.order_by(SupplierComplianceProfile.created_at.desc())
    return paginate_select(db, stmt, pagination)


def get_compliance_profile(
    db: Session,
    *,
    organization_id: str,
    profile_id: str,
) -> SupplierComplianceProfile:
    row = (
        db.execute(
            select(SupplierComplianceProfile)
            .where(
                SupplierComplianceProfile.id == profile_id,
                SupplierComplianceProfile.organization_id == organization_id,
            )
            .options(selectinload(SupplierComplianceProfile.checklists))
        )
        .scalar_one_or_none()
    )
    if row is None:
        raise NotFoundError("Compliance profile not found", details={"profile_id": profile_id})
    return row


def create_compliance_profile(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ComplianceProfileCreate,
) -> SupplierComplianceProfile:
    sup = db.execute(
        select(Supplier).where(
            Supplier.id == payload.supplier_id,
            Supplier.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if sup is None:
        raise NotFoundError("Supplier not found", details={"supplier_id": payload.supplier_id})

    dup = db.execute(
        select(SupplierComplianceProfile.id).where(
            SupplierComplianceProfile.organization_id == organization_id,
            SupplierComplianceProfile.supplier_id == sup.id,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Compliance profile already exists for supplier", details={"supplier_id": sup.id})

    profile = SupplierComplianceProfile(
        organization_id=organization_id,
        supplier_id=sup.id,
        risk_classification=payload.risk_classification,
        notes=payload.notes,
    )
    db.add(profile)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.profile_created",
        entity_type="supplier_compliance_profile",
        entity_id=profile.id,
    )
    db.commit()
    return get_compliance_profile(db, organization_id=organization_id, profile_id=profile.id)


def evaluate_compliance_checklist(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    profile_id: str,
    payload: ComplianceChecklistCreate,
) -> ComplianceChecklistRecord:
    profile = get_compliance_profile(db, organization_id=organization_id, profile_id=profile_id)
    if payload.rule_id:
        rule = db.execute(
            select(ComplianceRule.id).where(
                ComplianceRule.id == payload.rule_id,
                ComplianceRule.organization_id == organization_id,
            )
        ).scalar_one_or_none()
        if rule is None:
            raise NotFoundError("Compliance rule not found", details={"rule_id": payload.rule_id})

    rec = ComplianceChecklistRecord(
        organization_id=organization_id,
        profile_id=profile.id,
        rule_id=payload.rule_id,
        criterion_title=payload.criterion_title.strip(),
        passed=payload.passed,
        evidence_notes=payload.evidence_notes,
    )
    db.add(rec)
    db.flush()

    all_checks = (
        db.execute(
            select(ComplianceChecklistRecord).where(
                ComplianceChecklistRecord.profile_id == profile.id
            )
        )
        .scalars()
        .all()
    )
    passed_count = sum(1 for c in all_checks if c.passed)
    score = (
        (Decimal(passed_count) / Decimal(len(all_checks)) * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if all_checks
        else Decimal("0.00")
    )
    profile.checklist_score = score
    profile.last_reviewed_at = utc_now()
    profile.compliance_status = "compliant" if score >= Decimal("80.00") else "non_compliant"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.checklist_evaluated",
        entity_type="compliance_checklist",
        entity_id=rec.id,
    )
    db.commit()
    db.refresh(rec)
    return rec


def approve_compliance_profile(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    profile_id: str,
    approved: bool = True,
) -> SupplierComplianceProfile:
    profile = get_compliance_profile(db, organization_id=organization_id, profile_id=profile_id)
    profile.approval_status = "approved" if approved else "rejected"
    profile.last_reviewed_at = utc_now()
    if approved and profile.checklist_score >= Decimal("80.00"):
        profile.compliance_status = "compliant"
    elif not approved:
        profile.compliance_status = "non_compliant"

    sup = db.execute(select(Supplier).where(Supplier.id == profile.supplier_id)).scalar_one_or_none()
    if sup:
        sup.compliance_status = profile.compliance_status

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.profile_reviewed",
        entity_type="supplier_compliance_profile",
        entity_id=profile.id,
    )
    db.commit()
    return get_compliance_profile(db, organization_id=organization_id, profile_id=profile.id)


def list_certifications(
    db: Session,
    *,
    organization_id: str,
    supplier_id: str | None = None,
) -> list[SupplierCertification]:
    stmt = select(SupplierCertification).where(
        SupplierCertification.organization_id == organization_id
    )
    if supplier_id:
        stmt = stmt.where(SupplierCertification.supplier_id == supplier_id)
    return db.execute(stmt.order_by(SupplierCertification.expiry_date.asc())).scalars().all()


def create_certification(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: CertificationCreate,
) -> SupplierCertification:
    if payload.expiry_date <= payload.issued_date:
        raise ValidationDomainError("Certification expiry_date must be after issued_date")
    sup = db.execute(
        select(Supplier.id).where(
            Supplier.id == payload.supplier_id, Supplier.organization_id == organization_id
        )
    ).scalar_one_or_none()
    if sup is None:
        raise NotFoundError("Supplier not found", details={"supplier_id": payload.supplier_id})

    cert = SupplierCertification(
        organization_id=organization_id,
        supplier_id=payload.supplier_id,
        certification_name=payload.certification_name.strip(),
        issuing_body=payload.issuing_body.strip(),
        certificate_number=payload.certificate_number.strip(),
        issued_date=payload.issued_date,
        expiry_date=payload.expiry_date,
        document_url=payload.document_url,
    )
    db.add(cert)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.certification_recorded",
        entity_type="supplier_certification",
        entity_id=cert.id,
    )
    db.commit()
    db.refresh(cert)
    return cert


def list_expiring_certifications(
    db: Session,
    *,
    organization_id: str,
    within_days: int = 60,
) -> list[ExpiringCertificationAlert]:
    today = date.today()
    cutoff = today + timedelta(days=within_days)
    rows = (
        db.execute(
            select(SupplierCertification)
            .where(
                SupplierCertification.organization_id == organization_id,
                SupplierCertification.expiry_date <= cutoff,
            )
            .order_by(SupplierCertification.expiry_date.asc())
        )
        .scalars()
        .all()
    )
    return [
        ExpiringCertificationAlert(
            certification_id=c.id,
            supplier_id=c.supplier_id,
            certification_name=c.certification_name,
            certificate_number=c.certificate_number,
            expiry_date=c.expiry_date,
            days_remaining=(c.expiry_date - today).days,
        )
        for c in rows
    ]


def list_regulatory_documents(
    db: Session,
    *,
    organization_id: str,
    supplier_id: str | None = None,
) -> list[RegulatoryDocument]:
    stmt = select(RegulatoryDocument).where(RegulatoryDocument.organization_id == organization_id)
    if supplier_id:
        stmt = stmt.where(RegulatoryDocument.supplier_id == supplier_id)
    return db.execute(stmt.order_by(RegulatoryDocument.created_at.desc())).scalars().all()


def create_regulatory_document(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: RegulatoryDocumentCreate,
) -> RegulatoryDocument:
    if payload.supplier_id:
        sup = db.execute(
            select(Supplier.id).where(
                Supplier.id == payload.supplier_id, Supplier.organization_id == organization_id
            )
        ).scalar_one_or_none()
        if sup is None:
            raise NotFoundError("Supplier not found", details={"supplier_id": payload.supplier_id})
    if payload.product_id:
        prod = db.execute(
            select(Product.id).where(
                Product.id == payload.product_id, Product.organization_id == organization_id
            )
        ).scalar_one_or_none()
        if prod is None:
            raise NotFoundError("Product not found", details={"product_id": payload.product_id})

    doc = RegulatoryDocument(
        organization_id=organization_id,
        supplier_id=payload.supplier_id,
        product_id=payload.product_id,
        document_type=payload.document_type.strip(),
        jurisdiction=payload.jurisdiction.strip().upper(),
        title=payload.title.strip(),
        file_name=payload.file_name.strip(),
        file_url=payload.file_url,
        expiry_date=payload.expiry_date,
    )
    db.add(doc)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.document_uploaded",
        entity_type="regulatory_document",
        entity_id=doc.id,
    )
    db.commit()
    db.refresh(doc)
    return doc


def list_supplier_audits(
    db: Session,
    *,
    organization_id: str,
    supplier_id: str | None = None,
) -> list[SupplierAudit]:
    stmt = select(SupplierAudit).where(SupplierAudit.organization_id == organization_id)
    if supplier_id:
        stmt = stmt.where(SupplierAudit.supplier_id == supplier_id)
    return db.execute(stmt.order_by(SupplierAudit.scheduled_date.desc())).scalars().all()


def create_supplier_audit(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: SupplierAuditCreate,
) -> SupplierAudit:
    sup = db.execute(
        select(Supplier.id).where(
            Supplier.id == payload.supplier_id, Supplier.organization_id == organization_id
        )
    ).scalar_one_or_none()
    if sup is None:
        raise NotFoundError("Supplier not found", details={"supplier_id": payload.supplier_id})

    audit_num = (
        payload.audit_number.strip().upper()
        if payload.audit_number
        else f"AUD-{uuid4().hex[:8].upper()}"
    )
    audit = SupplierAudit(
        organization_id=organization_id,
        audit_number=audit_num,
        supplier_id=payload.supplier_id,
        audit_type=payload.audit_type,
        scheduled_date=payload.scheduled_date,
        lead_auditor=payload.lead_auditor.strip(),
        findings_summary=payload.findings_summary,
    )
    db.add(audit)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.audit_scheduled",
        entity_type="supplier_audit",
        entity_id=audit.id,
    )
    db.commit()
    db.refresh(audit)
    return audit


def update_supplier_audit(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    audit_id: str,
    payload: SupplierAuditUpdate,
) -> SupplierAudit:
    audit = db.execute(
        select(SupplierAudit).where(
            SupplierAudit.id == audit_id,
            SupplierAudit.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if audit is None:
        raise NotFoundError("Supplier audit not found", details={"audit_id": audit_id})
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(audit, field, value)
    if payload.status == "completed" and audit.completed_date is None:
        audit.completed_date = date.today()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.audit_updated",
        entity_type="supplier_audit",
        entity_id=audit.id,
    )
    db.commit()
    db.refresh(audit)
    return audit


def list_violations(
    db: Session,
    *,
    organization_id: str,
    status_filter: str | None = None,
) -> list[ComplianceViolation]:
    stmt = select(ComplianceViolation).where(
        ComplianceViolation.organization_id == organization_id
    )
    if status_filter:
        stmt = stmt.where(ComplianceViolation.status == status_filter)
    return db.execute(stmt.order_by(ComplianceViolation.created_at.desc())).scalars().all()


def create_violation(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ComplianceViolationCreate,
) -> ComplianceViolation:
    sup = db.execute(
        select(Supplier.id).where(
            Supplier.id == payload.supplier_id, Supplier.organization_id == organization_id
        )
    ).scalar_one_or_none()
    if sup is None:
        raise NotFoundError("Supplier not found", details={"supplier_id": payload.supplier_id})

    viol = ComplianceViolation(
        organization_id=organization_id,
        audit_id=payload.audit_id,
        supplier_id=payload.supplier_id,
        rule_id=payload.rule_id,
        severity=payload.severity,
        description=payload.description.strip(),
        corrective_action=payload.corrective_action,
        due_date=payload.due_date,
    )
    db.add(viol)
    db.flush()
    if payload.severity in ("high", "critical"):
        profile = db.execute(
            select(SupplierComplianceProfile).where(
                SupplierComplianceProfile.organization_id == organization_id,
                SupplierComplianceProfile.supplier_id == payload.supplier_id,
            )
        ).scalar_one_or_none()
        if profile:
            profile.risk_classification = payload.severity
            profile.compliance_status = "non_compliant"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.violation_recorded",
        entity_type="compliance_violation",
        entity_id=viol.id,
    )
    db.commit()
    db.refresh(viol)
    return viol


def update_violation(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    violation_id: str,
    payload: ComplianceViolationUpdate,
) -> ComplianceViolation:
    viol = db.execute(
        select(ComplianceViolation).where(
            ComplianceViolation.id == violation_id,
            ComplianceViolation.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if viol is None:
        raise NotFoundError("Compliance violation not found", details={"violation_id": violation_id})
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(viol, field, value)
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="compliance.violation_updated",
        entity_type="compliance_violation",
        entity_id=viol.id,
    )
    db.commit()
    db.refresh(viol)
    return viol


def get_compliance_dashboard(
    db: Session,
    *,
    organization_id: str,
) -> ComplianceDashboardSummary:
    profiles = (
        db.execute(
            select(SupplierComplianceProfile).where(
                SupplierComplianceProfile.organization_id == organization_id
            )
        )
        .scalars()
        .all()
    )
    rules = (
        db.execute(
            select(ComplianceRule).where(
                ComplianceRule.organization_id == organization_id,
                ComplianceRule.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    expiring = list_expiring_certifications(db, organization_id=organization_id, within_days=60)
    audits = list_supplier_audits(db, organization_id=organization_id)
    violations = list_violations(db, organization_id=organization_id)

    open_v = [v for v in violations if v.status != "verified_closed"]
    return ComplianceDashboardSummary(
        total_profiles=len(profiles),
        compliant_profiles=sum(1 for p in profiles if p.compliance_status == "compliant"),
        non_compliant_profiles=sum(1 for p in profiles if p.compliance_status == "non_compliant"),
        pending_profiles=sum(1 for p in profiles if p.compliance_status == "pending_review"),
        active_rules=len(rules),
        expiring_certifications_60d=len(expiring),
        total_audits=len(audits),
        open_violations=len(open_v),
        critical_violations=sum(1 for v in open_v if v.severity == "critical"),
    )
