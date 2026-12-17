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
    CorrectiveActionCreate,
    CorrectiveActionResponse,
    CorrectiveActionUpdate,
    QualityAuditReport,
    QualityDefectCreate,
    QualityDefectResponse,
    QualityDefectUpdate,
    QualityInspectionCreate,
    QualityInspectionResponse,
    QualityInspectionUpdate,
    SupplierQualityScorecard,
)
from app.services.quality_service import (
    add_checklist_item,
    create_capa,
    create_inspection,
    get_inspection,
    get_quality_audit_report,
    get_supplier_quality_scorecard,
    list_capa,
    list_defects,
    list_inspections,
    record_quality_defect,
    sync_supplier_quality_performance,
    update_capa,
    update_defect,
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


@router.get("/defects", response_model=list[QualityDefectResponse])
def get_defects(
    severity: str | None = Query(default=None),
    non_conformance_status: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("quality:read")),
    db: Session = Depends(get_db),
) -> list[QualityDefectResponse]:
    return [
        QualityDefectResponse.model_validate(d)
        for d in list_defects(
            db,
            organization_id=current_user.organization_id,
            severity=severity,
            status_filter=non_conformance_status,
        )
    ]


@router.post(
    "/inspections/{inspection_id}/defects",
    response_model=QualityDefectResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_inspection_defect(
    inspection_id: str,
    payload: QualityDefectCreate,
    current_user: User = Depends(require_permissions("quality:write")),
    db: Session = Depends(get_db),
) -> QualityDefectResponse:
    return record_quality_defect(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        inspection_id=inspection_id,
        payload=payload,
    )


@router.patch("/defects/{defect_id}", response_model=QualityDefectResponse)
def patch_defect(
    defect_id: str,
    payload: QualityDefectUpdate,
    current_user: User = Depends(require_permissions("quality:write")),
    db: Session = Depends(get_db),
) -> QualityDefectResponse:
    return update_defect(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        defect_id=defect_id,
        payload=payload,
    )


@router.get("/suppliers/{supplier_id}/scorecard", response_model=SupplierQualityScorecard)
def get_supplier_scorecard(
    supplier_id: str,
    current_user: User = Depends(require_permissions("quality:read")),
    db: Session = Depends(get_db),
) -> SupplierQualityScorecard:
    return get_supplier_quality_scorecard(
        db,
        organization_id=current_user.organization_id,
        supplier_id=supplier_id,
    )


@router.post("/suppliers/{supplier_id}/sync-scorecard", response_model=SupplierQualityScorecard)
def post_sync_supplier_scorecard(
    supplier_id: str,
    evaluation_period: str = Query(default="QUALITY-ROLLUP"),
    current_user: User = Depends(require_permissions("quality:write")),
    db: Session = Depends(get_db),
) -> SupplierQualityScorecard:
    return sync_supplier_quality_performance(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        supplier_id=supplier_id,
        evaluation_period=evaluation_period,
    )


@router.get("/audit-report", response_model=QualityAuditReport)
def get_audit_report(
    current_user: User = Depends(require_permissions("quality:read")),
    db: Session = Depends(get_db),
) -> QualityAuditReport:
    return get_quality_audit_report(db, organization_id=current_user.organization_id)


@router.get("/capa", response_model=list[CorrectiveActionResponse])
def get_capa_list(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permissions("quality:read")),
    db: Session = Depends(get_db),
) -> list[CorrectiveActionResponse]:
    return [
        CorrectiveActionResponse.model_validate(c)
        for c in list_capa(db, organization_id=current_user.organization_id, status_filter=status_filter)
    ]


@router.post("/capa", response_model=CorrectiveActionResponse, status_code=status.HTTP_201_CREATED)
def post_capa(
    payload: CorrectiveActionCreate,
    current_user: User = Depends(require_permissions("quality:write")),
    db: Session = Depends(get_db),
) -> CorrectiveActionResponse:
    return create_capa(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.patch("/capa/{capa_id}", response_model=CorrectiveActionResponse)
def patch_capa(
    capa_id: str,
    payload: CorrectiveActionUpdate,
    current_user: User = Depends(require_permissions("quality:write")),
    db: Session = Depends(get_db),
) -> CorrectiveActionResponse:
    return update_capa(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        capa_id=capa_id,
        payload=payload,
    )
