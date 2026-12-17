"""Supply Chain Compliance REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.compliance import (
    ComplianceChecklistCreate,
    ComplianceChecklistResponse,
    ComplianceProfileCreate,
    ComplianceProfileResponse,
    ComplianceRuleCreate,
    ComplianceRuleResponse,
)
from app.services.compliance_service import (
    approve_compliance_profile,
    create_compliance_profile,
    create_compliance_rule,
    evaluate_compliance_checklist,
    get_compliance_profile,
    list_compliance_profiles,
    list_compliance_rules,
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
