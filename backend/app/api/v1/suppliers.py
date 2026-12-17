"""Supplier Management REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.supplier import (
    SupplierComparisonItem,
    SupplierContactCreate,
    SupplierContactResponse,
    SupplierContractCreate,
    SupplierContractResponse,
    SupplierCreate,
    SupplierDetailResponse,
    SupplierPerformanceCreate,
    SupplierPerformanceResponse,
    SupplierResponse,
    SupplierUpdate,
)
from app.services.supplier_service import (
    add_supplier_contact,
    add_supplier_contract,
    compare_suppliers,
    create_supplier,
    get_supplier,
    list_suppliers,
    record_supplier_performance,
    update_supplier,
    verify_supplier_onboarding,
)

router = APIRouter(prefix="/suppliers")


@router.get("/compare", response_model=list[SupplierComparisonItem])
def get_supplier_comparison(
    ids: str = Query(description="Comma-separated supplier IDs"),
    current_user: User = Depends(require_permissions("suppliers:read")),
    db: Session = Depends(get_db),
) -> list[SupplierComparisonItem]:
    supplier_ids = [item.strip() for item in ids.split(",") if item.strip()]
    return compare_suppliers(db, organization_id=current_user.organization_id, supplier_ids=supplier_ids)


@router.get("", response_model=PaginatedResponse[SupplierResponse])
def get_suppliers(
    search: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    onboarding_status: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("suppliers:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SupplierResponse]:
    rows, meta = list_suppliers(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        search=search,
        risk_level=risk_level,
        onboarding_status=onboarding_status,
    )
    return PaginatedResponse[SupplierResponse](
        items=[SupplierResponse.model_validate(s) for s in rows],
        meta=meta,
    )


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def post_supplier(
    payload: SupplierCreate,
    current_user: User = Depends(require_permissions("suppliers:write")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return create_supplier(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/{supplier_id}", response_model=SupplierDetailResponse)
def get_supplier_detail(
    supplier_id: str,
    current_user: User = Depends(require_permissions("suppliers:read")),
    db: Session = Depends(get_db),
) -> SupplierDetailResponse:
    return get_supplier(
        db,
        organization_id=current_user.organization_id,
        supplier_id=supplier_id,
        include_relations=True,
    )


@router.patch("/{supplier_id}", response_model=SupplierResponse)
def patch_supplier(
    supplier_id: str,
    payload: SupplierUpdate,
    current_user: User = Depends(require_permissions("suppliers:write")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return update_supplier(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        supplier_id=supplier_id,
        payload=payload,
    )


@router.post("/{supplier_id}/verify", response_model=SupplierResponse)
def post_verify_supplier(
    supplier_id: str,
    current_user: User = Depends(require_permissions("suppliers:write")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return verify_supplier_onboarding(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        supplier_id=supplier_id,
    )


@router.post("/{supplier_id}/contacts", response_model=SupplierContactResponse, status_code=status.HTTP_201_CREATED)
def post_supplier_contact(
    supplier_id: str,
    payload: SupplierContactCreate,
    current_user: User = Depends(require_permissions("suppliers:write")),
    db: Session = Depends(get_db),
) -> SupplierContactResponse:
    return add_supplier_contact(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        supplier_id=supplier_id,
        payload=payload,
    )


@router.post("/{supplier_id}/contracts", response_model=SupplierContractResponse, status_code=status.HTTP_201_CREATED)
def post_supplier_contract(
    supplier_id: str,
    payload: SupplierContractCreate,
    current_user: User = Depends(require_permissions("suppliers:write")),
    db: Session = Depends(get_db),
) -> SupplierContractResponse:
    return add_supplier_contract(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        supplier_id=supplier_id,
        payload=payload,
    )


@router.post("/{supplier_id}/performance", response_model=SupplierPerformanceResponse, status_code=status.HTTP_201_CREATED)
def post_supplier_performance(
    supplier_id: str,
    payload: SupplierPerformanceCreate,
    current_user: User = Depends(require_permissions("suppliers:write")),
    db: Session = Depends(get_db),
) -> SupplierPerformanceResponse:
    return record_supplier_performance(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        supplier_id=supplier_id,
        payload=payload,
    )
