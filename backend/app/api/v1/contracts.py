"""Contract Lifecycle Management REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.contract import (
    ContractApprovalDecision,
    ContractAuditEventResponse,
    ContractCreate,
    ContractDetailResponse,
    ContractDocumentCreate,
    ContractDocumentResponse,
    ContractExpiryAlert,
    ContractPerformanceSummary,
    ContractRejectRequest,
    ContractRenewRequest,
    ContractResponse,
    ContractSLACreate,
    ContractSLAMetricCreate,
    ContractSLAMetricResponse,
    ContractSLAResponse,
    ContractUpdate,
    ContractVersionCreate,
    ContractVersionResponse,
)
from app.services.contract_service import (
    add_contract_document,
    add_contract_sla,
    add_contract_version,
    approve_contract,
    create_contract,
    get_contract,
    get_contract_performance,
    list_contracts,
    list_expiring_contracts,
    record_contract_sla_metric,
    reject_contract,
    renew_contract,
    submit_contract_for_approval,
    update_contract,
)

router = APIRouter(prefix="/contracts")


@router.get("", response_model=PaginatedResponse[ContractResponse])
def get_contracts(
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    approval_status: str | None = Query(default=None),
    category: str | None = Query(default=None),
    supplier_id: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ContractResponse]:
    rows, meta = list_contracts(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        search=search,
        status_filter=status_filter,
        approval_status=approval_status,
        category=category,
        supplier_id=supplier_id,
    )
    return PaginatedResponse[ContractResponse](
        items=[ContractResponse.model_validate(c) for c in rows],
        meta=meta,
    )


@router.post("", response_model=ContractDetailResponse, status_code=status.HTTP_201_CREATED)
def post_contract(
    payload: ContractCreate,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> ContractDetailResponse:
    return create_contract(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/expiring", response_model=list[ContractExpiryAlert])
def get_expiring_contracts(
    within_days: int = Query(default=60, ge=1, le=365),
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> list[ContractExpiryAlert]:
    return list_expiring_contracts(
        db,
        organization_id=current_user.organization_id,
        within_days=within_days,
    )


@router.get("/{contract_id}", response_model=ContractDetailResponse)
def get_contract_detail(
    contract_id: str,
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> ContractDetailResponse:
    return get_contract(
        db,
        organization_id=current_user.organization_id,
        contract_id=contract_id,
        include_relations=True,
    )


@router.patch("/{contract_id}", response_model=ContractDetailResponse)
def patch_contract(
    contract_id: str,
    payload: ContractUpdate,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> ContractDetailResponse:
    return update_contract(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        payload=payload,
    )


@router.post("/{contract_id}/versions", response_model=ContractVersionResponse, status_code=status.HTTP_201_CREATED)
def post_contract_version(
    contract_id: str,
    payload: ContractVersionCreate,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> ContractVersionResponse:
    return add_contract_version(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        payload=payload,
    )


@router.post("/{contract_id}/documents", response_model=ContractDocumentResponse, status_code=status.HTTP_201_CREATED)
def post_contract_document(
    contract_id: str,
    payload: ContractDocumentCreate,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> ContractDocumentResponse:
    return add_contract_document(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        payload=payload,
    )


@router.get("/{contract_id}/audit-events", response_model=list[ContractAuditEventResponse])
def get_contract_audit_events(
    contract_id: str,
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> list[ContractAuditEventResponse]:
    contract = get_contract(
        db,
        organization_id=current_user.organization_id,
        contract_id=contract_id,
        include_relations=True,
    )
    return [ContractAuditEventResponse.model_validate(ev) for ev in contract.audit_events]


@router.post("/{contract_id}/submit", response_model=ContractDetailResponse)
def post_submit_contract(
    contract_id: str,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> ContractDetailResponse:
    return submit_contract_for_approval(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
    )


@router.post("/{contract_id}/approve", response_model=ContractDetailResponse)
def post_approve_contract(
    contract_id: str,
    payload: ContractApprovalDecision | None = None,
    current_user: User = Depends(require_permissions("contracts:approve")),
    db: Session = Depends(get_db),
) -> ContractDetailResponse:
    return approve_contract(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        decision_notes=payload.decision_notes if payload else None,
    )


@router.post("/{contract_id}/reject", response_model=ContractDetailResponse)
def post_reject_contract(
    contract_id: str,
    payload: ContractRejectRequest,
    current_user: User = Depends(require_permissions("contracts:approve")),
    db: Session = Depends(get_db),
) -> ContractDetailResponse:
    return reject_contract(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        reason=payload.reason,
    )


@router.post("/{contract_id}/slas", response_model=ContractSLAResponse, status_code=status.HTTP_201_CREATED)
def post_contract_sla(
    contract_id: str,
    payload: ContractSLACreate,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> ContractSLAResponse:
    return add_contract_sla(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        payload=payload,
    )


@router.post("/{contract_id}/sla-metrics", response_model=ContractSLAMetricResponse, status_code=status.HTTP_201_CREATED)
def post_contract_sla_metric(
    contract_id: str,
    payload: ContractSLAMetricCreate,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> ContractSLAMetricResponse:
    return record_contract_sla_metric(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        payload=payload,
    )


@router.get("/{contract_id}/performance", response_model=ContractPerformanceSummary)
def get_contract_sla_performance(
    contract_id: str,
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> ContractPerformanceSummary:
    return get_contract_performance(
        db,
        organization_id=current_user.organization_id,
        contract_id=contract_id,
    )


@router.post("/{contract_id}/renew", response_model=ContractDetailResponse, status_code=status.HTTP_201_CREATED)
def post_renew_contract(
    contract_id: str,
    payload: ContractRenewRequest,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> ContractDetailResponse:
    return renew_contract(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        payload=payload,
    )
