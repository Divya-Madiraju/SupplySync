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
)
from app.services.ml_delay_service import list_delay_predictions, predict_shipment_delay
from app.services.ml_forecasting_service import generate_demand_forecast, list_demand_forecasts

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
