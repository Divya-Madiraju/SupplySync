"""Quality Control Management REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.quality import (
    ChecklistItemCreate,
    ChecklistItemResponse,
    QualityInspectionCreate,
    QualityInspectionResponse,
    QualityInspectionUpdate,
)
from app.services.quality_service import (
    add_checklist_item,
    create_inspection,
    get_inspection,
    list_inspections,
    update_inspection,
)

router = APIRouter(prefix="/quality")


@router.get("/inspections", response_model=PaginatedResponse[QualityInspectionResponse])
def get_inspections(
    search: str | None = Query(default=None),
    disposition: str | None = Query(default=None),
    supplier_id: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("quality:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[QualityInspectionResponse]:
    rows, meta = list_inspections(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        search=search,
        disposition=disposition,
        supplier_id=supplier_id,
    )
    return PaginatedResponse[QualityInspectionResponse](
        items=[QualityInspectionResponse.model_validate(i) for i in rows],
        meta=meta,
    )


@router.post("/inspections", response_model=QualityInspectionResponse, status_code=status.HTTP_201_CREATED)
def post_inspection(
    payload: QualityInspectionCreate,
    current_user: User = Depends(require_permissions("quality:write")),
    db: Session = Depends(get_db),
) -> QualityInspectionResponse:
    return create_inspection(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/inspections/{inspection_id}", response_model=QualityInspectionResponse)
def get_inspection_detail(
    inspection_id: str,
    current_user: User = Depends(require_permissions("quality:read")),
    db: Session = Depends(get_db),
) -> QualityInspectionResponse:
    return get_inspection(
        db,
        organization_id=current_user.organization_id,
        inspection_id=inspection_id,
    )


@router.patch("/inspections/{inspection_id}", response_model=QualityInspectionResponse)
def patch_inspection(
    inspection_id: str,
    payload: QualityInspectionUpdate,
    current_user: User = Depends(require_permissions("quality:write")),
    db: Session = Depends(get_db),
) -> QualityInspectionResponse:
    return update_inspection(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        inspection_id=inspection_id,
        payload=payload,
    )


@router.post(
    "/inspections/{inspection_id}/checklist",
    response_model=ChecklistItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_checklist_item(
    inspection_id: str,
    payload: ChecklistItemCreate,
    current_user: User = Depends(require_permissions("quality:write")),
    db: Session = Depends(get_db),
) -> ChecklistItemResponse:
    return add_checklist_item(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        inspection_id=inspection_id,
        payload=payload,
    )
