"""AI/ML Supply Chain Intelligence REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.intelligence import (
    AnomalyAlertResponse,
    AnomalyAlertUpdate,
    AnomalyScanResponse,
    DelayPredictionRequest,
    DelayPredictionResponse,
    DemandForecastRequest,
    DemandForecastResponse,
    InventoryOptimizationResponse,
    ProcurementIntelligenceResponse,
    SupplierRiskAssessmentResponse,
    SupplierRiskEvaluateRequest,
    SupplyChainRiskSummaryResponse,
    SustainabilityEvaluateRequest,
    SustainabilityReportResponse,
)
from app.services.ml_anomaly_service import (
    list_anomaly_alerts,
    run_anomaly_detection_scan,
    update_anomaly_investigation,
)
from app.services.ml_delay_service import list_delay_predictions, predict_shipment_delay
from app.services.ml_forecasting_service import generate_demand_forecast, list_demand_forecasts
from app.services.ml_optimization_service import compute_inventory_optimization
from app.services.ml_procurement_service import compute_procurement_intelligence
from app.services.ml_risk_service import (
    get_supply_chain_vulnerability_summary,
    list_supplier_risk_assessments,
    run_supplier_risk_assessment,
)
from app.services.ml_sustainability_service import (
    evaluate_sustainability_footprint,
    list_sustainability_reports,
)

router = APIRouter(prefix="/intelligence")


@router.post(
    "/demand-forecast",
    response_model=DemandForecastResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_demand_forecast(
    payload: DemandForecastRequest,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> DemandForecastResponse:
    return generate_demand_forecast(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/demand-forecast", response_model=list[DemandForecastResponse])
def get_demand_forecasts(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> list[DemandForecastResponse]:
    return list_demand_forecasts(db, organization_id=current_user.organization_id)


@router.post(
    "/delay-prediction",
    response_model=DelayPredictionResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_delay_prediction(
    payload: DelayPredictionRequest,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> DelayPredictionResponse:
    return predict_shipment_delay(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post(
    "/delay-prediction/shipment/{shipment_id}",
    response_model=DelayPredictionResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_delay_prediction_for_shipment(
    shipment_id: str,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> DelayPredictionResponse:
    return predict_shipment_delay(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=DelayPredictionRequest(shipment_id=shipment_id),
    )


@router.get("/delay-prediction", response_model=list[DelayPredictionResponse])
def get_delay_predictions(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> list[DelayPredictionResponse]:
    return list_delay_predictions(db, organization_id=current_user.organization_id)


@router.post(
    "/supplier-risk",
    response_model=list[SupplierRiskAssessmentResponse],
    status_code=status.HTTP_201_CREATED,
)
def evaluate_supplier_risk(
    payload: SupplierRiskEvaluateRequest,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> list[SupplierRiskAssessmentResponse]:
    return run_supplier_risk_assessment(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        supplier_id=payload.supplier_id,
    )


@router.get("/supplier-risk", response_model=list[SupplierRiskAssessmentResponse])
def get_supplier_risk_history(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> list[SupplierRiskAssessmentResponse]:
    return list_supplier_risk_assessments(db, organization_id=current_user.organization_id)


@router.get("/supply-chain-risk", response_model=SupplyChainRiskSummaryResponse)
def get_supply_chain_risk(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> SupplyChainRiskSummaryResponse:
    return get_supply_chain_vulnerability_summary(
        db, organization_id=current_user.organization_id
    )


@router.get("/inventory-optimization", response_model=InventoryOptimizationResponse)
def get_inventory_optimization(
    warehouse_id: str | None = Query(default=None),
    service_level: float = Query(default=0.95, ge=0.80, le=0.99),
    holding_rate: float = Query(default=0.22, ge=0.05, le=0.60),
    fixed_order_cost: float = Query(default=75.0, ge=5.0, le=5000.0),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> InventoryOptimizationResponse:
    return compute_inventory_optimization(
        db,
        organization_id=current_user.organization_id,
        warehouse_id=warehouse_id,
        service_level=service_level,
        holding_rate=holding_rate,
        fixed_order_cost=fixed_order_cost,
    )


@router.get("/procurement", response_model=ProcurementIntelligenceResponse)
def get_procurement_intelligence(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> ProcurementIntelligenceResponse:
    return compute_procurement_intelligence(
        db, organization_id=current_user.organization_id
    )


@router.post("/anomalies/scan", response_model=AnomalyScanResponse)
def scan_anomalies(
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> AnomalyScanResponse:
    return run_anomaly_detection_scan(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
    )


@router.get("/anomalies", response_model=list[AnomalyAlertResponse])
def get_anomaly_alerts(
    status_filter: str | None = Query(default=None, alias="status"),
    domain: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> list[AnomalyAlertResponse]:
    return list_anomaly_alerts(
        db,
        organization_id=current_user.organization_id,
        status=status_filter,
        domain=domain,
    )


@router.patch("/anomalies/{alert_id}", response_model=AnomalyAlertResponse)
def patch_anomaly_alert(
    alert_id: str,
    payload: AnomalyAlertUpdate,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> AnomalyAlertResponse:
    return update_anomaly_investigation(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        alert_id=alert_id,
        payload=payload,
    )


@router.post(
    "/sustainability",
    response_model=SustainabilityReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_sustainability_assessment(
    payload: SustainabilityEvaluateRequest,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> SustainabilityReportResponse:
    return evaluate_sustainability_footprint(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/sustainability", response_model=list[SustainabilityReportResponse])
def get_sustainability_reports(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> list[SustainabilityReportResponse]:
    return list_sustainability_reports(db, organization_id=current_user.organization_id)
