"""Service layer for Configurable Compliance Rules, Profiles, and Checklists."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.compliance import (
    ComplianceChecklistRecord,
    ComplianceRule,
    SupplierComplianceProfile,
)
from app.models.supplier import Supplier
from app.schemas.compliance import (
    ComplianceChecklistCreate,
    ComplianceProfileCreate,
    ComplianceRuleCreate,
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
