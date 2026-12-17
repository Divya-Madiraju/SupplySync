"""Supply Chain Compliance REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.compliance import (
    CertificationCreate,
    CertificationResponse,
    ComplianceChecklistCreate,
    ComplianceChecklistResponse,
    ComplianceDashboardSummary,
    ComplianceProfileCreate,
    ComplianceProfileResponse,
    ComplianceRuleCreate,
    ComplianceRuleResponse,
    ComplianceViolationCreate,
    ComplianceViolationResponse,
    ComplianceViolationUpdate,
    ExpiringCertificationAlert,
    RegulatoryDocumentCreate,
    RegulatoryDocumentResponse,
    SupplierAuditCreate,
    SupplierAuditResponse,
    SupplierAuditUpdate,
)
from app.services.compliance_service import (
    approve_compliance_profile,
    create_certification,
    create_compliance_profile,
    create_compliance_rule,
    create_regulatory_document,
    create_supplier_audit,
    create_violation,
    evaluate_compliance_checklist,
    get_compliance_dashboard,
    get_compliance_profile,
    list_certifications,
    list_compliance_profiles,
    list_compliance_rules,
    list_expiring_certifications,
    list_regulatory_documents,
    list_supplier_audits,
    list_violations,
    update_supplier_audit,
    update_violation,
)

router = APIRouter(prefix="/compliance")


@router.get("/rules", response_model=list[ComplianceRuleResponse])
def get_rules(
    jurisdiction: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> list[ComplianceRuleResponse]:
    return [
        ComplianceRuleResponse.model_validate(r)
        for r in list_compliance_rules(
            db, organization_id=current_user.organization_id, jurisdiction=jurisdiction
        )
    ]


@router.post("/rules", response_model=ComplianceRuleResponse, status_code=status.HTTP_201_CREATED)
def post_rule(
    payload: ComplianceRuleCreate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> ComplianceRuleResponse:
    return create_compliance_rule(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/profiles", response_model=PaginatedResponse[ComplianceProfileResponse])
def get_profiles(
    compliance_status: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ComplianceProfileResponse]:
    rows, meta = list_compliance_profiles(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        compliance_status=compliance_status,
    )
    return PaginatedResponse[ComplianceProfileResponse](
        items=[ComplianceProfileResponse.model_validate(p) for p in rows],
        meta=meta,
    )


@router.post("/profiles", response_model=ComplianceProfileResponse, status_code=status.HTTP_201_CREATED)
def post_profile(
    payload: ComplianceProfileCreate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> ComplianceProfileResponse:
    return create_compliance_profile(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/profiles/{profile_id}", response_model=ComplianceProfileResponse)
def get_profile_detail(
    profile_id: str,
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> ComplianceProfileResponse:
    return get_compliance_profile(
        db, organization_id=current_user.organization_id, profile_id=profile_id
    )


@router.post(
    "/profiles/{profile_id}/checklists",
    response_model=ComplianceChecklistResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_profile_checklist(
    profile_id: str,
    payload: ComplianceChecklistCreate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> ComplianceChecklistResponse:
    return evaluate_compliance_checklist(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        profile_id=profile_id,
        payload=payload,
    )


@router.post("/profiles/{profile_id}/approve", response_model=ComplianceProfileResponse)
def post_approve_profile(
    profile_id: str,
    approved: bool = Query(default=True),
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> ComplianceProfileResponse:
    return approve_compliance_profile(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        profile_id=profile_id,
        approved=approved,
    )


@router.get("/certifications", response_model=list[CertificationResponse])
def get_certifications(
    supplier_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> list[CertificationResponse]:
    return [
        CertificationResponse.model_validate(c)
        for c in list_certifications(
            db, organization_id=current_user.organization_id, supplier_id=supplier_id
        )
    ]


@router.post("/certifications", response_model=CertificationResponse, status_code=status.HTTP_201_CREATED)
def post_certification(
    payload: CertificationCreate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> CertificationResponse:
    return create_certification(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/certifications/expiring", response_model=list[ExpiringCertificationAlert])
def get_expiring_certifications(
    within_days: int = Query(default=60, ge=1, le=365),
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> list[ExpiringCertificationAlert]:
    return list_expiring_certifications(
        db, organization_id=current_user.organization_id, within_days=within_days
    )


@router.get("/documents", response_model=list[RegulatoryDocumentResponse])
def get_documents(
    supplier_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> list[RegulatoryDocumentResponse]:
    return [
        RegulatoryDocumentResponse.model_validate(d)
        for d in list_regulatory_documents(
            db, organization_id=current_user.organization_id, supplier_id=supplier_id
        )
    ]


@router.post("/documents", response_model=RegulatoryDocumentResponse, status_code=status.HTTP_201_CREATED)
def post_document(
    payload: RegulatoryDocumentCreate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> RegulatoryDocumentResponse:
    return create_regulatory_document(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/audits", response_model=list[SupplierAuditResponse])
def get_audits(
    supplier_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> list[SupplierAuditResponse]:
    return [
        SupplierAuditResponse.model_validate(a)
        for a in list_supplier_audits(
            db, organization_id=current_user.organization_id, supplier_id=supplier_id
        )
    ]


@router.post("/audits", response_model=SupplierAuditResponse, status_code=status.HTTP_201_CREATED)
def post_audit(
    payload: SupplierAuditCreate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> SupplierAuditResponse:
    return create_supplier_audit(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.patch("/audits/{audit_id}", response_model=SupplierAuditResponse)
def patch_audit(
    audit_id: str,
    payload: SupplierAuditUpdate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> SupplierAuditResponse:
    return update_supplier_audit(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        audit_id=audit_id,
        payload=payload,
    )


@router.get("/violations", response_model=list[ComplianceViolationResponse])
def get_violations(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> list[ComplianceViolationResponse]:
    return [
        ComplianceViolationResponse.model_validate(v)
        for v in list_violations(
            db, organization_id=current_user.organization_id, status_filter=status_filter
        )
    ]


@router.post("/violations", response_model=ComplianceViolationResponse, status_code=status.HTTP_201_CREATED)
def post_violation(
    payload: ComplianceViolationCreate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> ComplianceViolationResponse:
    return create_violation(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.patch("/violations/{violation_id}", response_model=ComplianceViolationResponse)
def patch_violation(
    violation_id: str,
    payload: ComplianceViolationUpdate,
    current_user: User = Depends(require_permissions("compliance:write")),
    db: Session = Depends(get_db),
) -> ComplianceViolationResponse:
    return update_violation(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        violation_id=violation_id,
        payload=payload,
    )


@router.get("/dashboard", response_model=ComplianceDashboardSummary)
def get_dashboard(
    current_user: User = Depends(require_permissions("compliance:read")),
    db: Session = Depends(get_db),
) -> ComplianceDashboardSummary:
    return get_compliance_dashboard(db, organization_id=current_user.organization_id)
