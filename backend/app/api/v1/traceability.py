"""Product Traceability & Batch Lineage REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.traceability import (
    BatchLineageReportResponse,
    BatchOriginCreate,
    BatchOriginResponse,
    ProductRecallCreate,
    ProductRecallResponse,
    RecallNotificationCreate,
    RecallResolveRequest,
    TraceabilityEventCreate,
)
from app.services.traceability_service import (
    add_recall_notification,
    add_traceability_event,
    create_batch_origin,
    get_batch,
    get_batch_lineage_report,
    get_recall,
    initiate_product_recall,
    list_batches,
    list_recalls,
    resolve_product_recall,
)

router = APIRouter(prefix="/traceability")


@router.get("/batches", response_model=PaginatedResponse[BatchOriginResponse])
def get_batches(
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("traceability:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[BatchOriginResponse]:
    rows, meta = list_batches(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        search=search,
        status_filter=status_filter,
    )
    return PaginatedResponse(
        items=[BatchOriginResponse.model_validate(r) for r in rows],
        meta=meta,
    )


@router.post("/batches", response_model=BatchOriginResponse, status_code=status.HTTP_201_CREATED)
def post_batch(
    payload: BatchOriginCreate,
    current_user: User = Depends(require_permissions("traceability:write")),
    db: Session = Depends(get_db),
) -> BatchOriginResponse:
    return create_batch_origin(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/batches/{batch_id}", response_model=BatchOriginResponse)
def get_batch_detail(
    batch_id: str,
    current_user: User = Depends(require_permissions("traceability:read")),
    db: Session = Depends(get_db),
) -> BatchOriginResponse:
    return get_batch(db, organization_id=current_user.organization_id, batch_id=batch_id)


@router.get("/batches/{batch_id}/lineage", response_model=BatchLineageReportResponse)
def get_lineage(
    batch_id: str,
    current_user: User = Depends(require_permissions("traceability:read")),
    db: Session = Depends(get_db),
) -> BatchLineageReportResponse:
    return get_batch_lineage_report(
        db, organization_id=current_user.organization_id, batch_id=batch_id
    )


@router.post(
    "/batches/{batch_id}/events",
    response_model=BatchOriginResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_batch_event(
    batch_id: str,
    payload: TraceabilityEventCreate,
    current_user: User = Depends(require_permissions("traceability:write")),
    db: Session = Depends(get_db),
) -> BatchOriginResponse:
    return add_traceability_event(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        batch_id=batch_id,
        payload=payload,
    )


@router.get("/recalls", response_model=list[ProductRecallResponse])
def get_recalls(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permissions("traceability:read")),
    db: Session = Depends(get_db),
) -> list[ProductRecallResponse]:
    return [
        ProductRecallResponse.model_validate(r)
        for r in list_recalls(
            db, organization_id=current_user.organization_id, status_filter=status_filter
        )
    ]


@router.post("/recalls", response_model=ProductRecallResponse, status_code=status.HTTP_201_CREATED)
def post_recall(
    payload: ProductRecallCreate,
    current_user: User = Depends(require_permissions("traceability:write")),
    db: Session = Depends(get_db),
) -> ProductRecallResponse:
    return initiate_product_recall(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/recalls/{recall_id}", response_model=ProductRecallResponse)
def get_recall_detail(
    recall_id: str,
    current_user: User = Depends(require_permissions("traceability:read")),
    db: Session = Depends(get_db),
) -> ProductRecallResponse:
    return get_recall(db, organization_id=current_user.organization_id, recall_id=recall_id)


@router.post(
    "/recalls/{recall_id}/notifications",
    response_model=ProductRecallResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_recall_notification(
    recall_id: str,
    payload: RecallNotificationCreate,
    current_user: User = Depends(require_permissions("traceability:write")),
    db: Session = Depends(get_db),
) -> ProductRecallResponse:
    return add_recall_notification(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        recall_id=recall_id,
        payload=payload,
    )


@router.post("/recalls/{recall_id}/resolve", response_model=ProductRecallResponse)
def post_resolve_recall(
    recall_id: str,
    payload: RecallResolveRequest,
    current_user: User = Depends(require_permissions("traceability:write")),
    db: Session = Depends(get_db),
) -> ProductRecallResponse:
    return resolve_product_recall(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        recall_id=recall_id,
        resolution_summary=payload.resolution_summary,
    )
