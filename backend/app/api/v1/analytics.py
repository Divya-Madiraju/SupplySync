"""Enterprise Business Intelligence & Reporting REST API routes."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.analytics import (
    CustomDashboardCreate,
    CustomDashboardResponse,
    ExecutiveBiOverviewResponse,
    InventoryBiAnalyticsResponse,
    KpiSnapshotCreate,
    KpiSnapshotResponse,
    ProcurementBiAnalyticsResponse,
    SupplierAnalyticsComparisonResponse,
)
from app.services.analytics_service import (
    create_custom_dashboard,
    create_kpi_snapshot,
    export_overview_csv,
    get_executive_bi_overview,
    get_inventory_bi_analytics,
    get_procurement_bi_analytics,
    get_supplier_comparative_analytics,
    list_custom_dashboards,
    list_kpi_snapshots,
)

router = APIRouter(prefix="/analytics")


@router.get("/overview", response_model=ExecutiveBiOverviewResponse)
def get_bi_overview(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    warehouse_id: str | None = Query(default=None),
    supplier_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> ExecutiveBiOverviewResponse:
    return get_executive_bi_overview(
        db,
        organization_id=current_user.organization_id,
        start_date=start_date,
        end_date=end_date,
        warehouse_id=warehouse_id,
        supplier_id=supplier_id,
    )


@router.get("/export")
def export_bi_report(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    warehouse_id: str | None = Query(default=None),
    supplier_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> Response:
    overview = get_executive_bi_overview(
        db,
        organization_id=current_user.organization_id,
        start_date=start_date,
        end_date=end_date,
        warehouse_id=warehouse_id,
        supplier_id=supplier_id,
    )
    csv_body = export_overview_csv(overview)
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=supplysync-bi-overview.csv"},
    )


@router.get("/dashboards", response_model=list[CustomDashboardResponse])
def get_dashboards(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> list[CustomDashboardResponse]:
    return list_custom_dashboards(db, organization_id=current_user.organization_id)


@router.post("/dashboards", response_model=CustomDashboardResponse, status_code=status.HTTP_201_CREATED)
def post_dashboard(
    payload: CustomDashboardCreate,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> CustomDashboardResponse:
    return create_custom_dashboard(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/snapshots", response_model=list[KpiSnapshotResponse])
def get_snapshots(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> list[KpiSnapshotResponse]:
    return list_kpi_snapshots(db, organization_id=current_user.organization_id)


@router.post("/snapshots", response_model=KpiSnapshotResponse, status_code=status.HTTP_201_CREATED)
def post_snapshot(
    payload: KpiSnapshotCreate,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> KpiSnapshotResponse:
    return create_kpi_snapshot(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/suppliers", response_model=SupplierAnalyticsComparisonResponse)
def get_supplier_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> SupplierAnalyticsComparisonResponse:
    return get_supplier_comparative_analytics(
        db,
        organization_id=current_user.organization_id,
        start_date=start_date,
        end_date=end_date,
        category=category,
    )


@router.get("/procurement", response_model=ProcurementBiAnalyticsResponse)
def get_procurement_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    supplier_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> ProcurementBiAnalyticsResponse:
    return get_procurement_bi_analytics(
        db,
        organization_id=current_user.organization_id,
        start_date=start_date,
        end_date=end_date,
        supplier_id=supplier_id,
    )


@router.get("/inventory", response_model=InventoryBiAnalyticsResponse)
def get_inventory_analytics(
    warehouse_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> InventoryBiAnalyticsResponse:
    return get_inventory_bi_analytics(
        db,
        organization_id=current_user.organization_id,
        warehouse_id=warehouse_id,
        start_date=start_date,
        end_date=end_date,
    )
