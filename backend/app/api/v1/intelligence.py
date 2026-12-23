"""AI/ML Supply Chain Intelligence REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.intelligence import (
    DelayPredictionRequest,
    DelayPredictionResponse,
    DemandForecastRequest,
    DemandForecastResponse,
    SupplierRiskAssessmentResponse,
    SupplierRiskEvaluateRequest,
    SupplyChainRiskSummaryResponse,
)
from app.services.ml_delay_service import list_delay_predictions, predict_shipment_delay
from app.services.ml_forecasting_service import generate_demand_forecast, list_demand_forecasts
from app.services.ml_risk_service import (
    get_supply_chain_vulnerability_summary,
    list_supplier_risk_assessments,
    run_supplier_risk_assessment,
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
