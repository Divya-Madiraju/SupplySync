"""Cold Chain Monitoring & Excursion Alert REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.coldchain import (
    ColdChainComplianceReportResponse,
    ColdChainProfileCreate,
    ColdChainProfileResponse,
    TemperatureExcursionAlertResponse,
    TemperatureReadingCreate,
    TemperatureReadingResponse,
)
from app.services.coldchain_service import (
    acknowledge_excursion_alert,
    create_cold_chain_profile,
    get_cold_chain_compliance_report,
    list_cold_chain_profiles,
    list_excursion_alerts,
    list_temperature_readings,
    record_temperature_reading,
)

router = APIRouter(prefix="/coldchain")


@router.get("/profiles", response_model=list[ColdChainProfileResponse])
def get_profiles(
    current_user: User = Depends(require_permissions("coldchain:read")),
    db: Session = Depends(get_db),
) -> list[ColdChainProfileResponse]:
    return [
        ColdChainProfileResponse.model_validate(p)
        for p in list_cold_chain_profiles(db, organization_id=current_user.organization_id)
    ]


@router.post("/profiles", response_model=ColdChainProfileResponse, status_code=status.HTTP_201_CREATED)
def post_profile(
    payload: ColdChainProfileCreate,
    current_user: User = Depends(require_permissions("coldchain:write")),
    db: Session = Depends(get_db),
) -> ColdChainProfileResponse:
    return create_cold_chain_profile(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/readings", response_model=list[TemperatureReadingResponse])
def get_readings(
    profile_id: str | None = Query(default=None),
    warehouse_id: str | None = Query(default=None),
    shipment_id: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("coldchain:read")),
    db: Session = Depends(get_db),
) -> list[TemperatureReadingResponse]:
    return [
        TemperatureReadingResponse.model_validate(r)
        for r in list_temperature_readings(
            db,
            organization_id=current_user.organization_id,
            profile_id=profile_id,
            warehouse_id=warehouse_id,
            shipment_id=shipment_id,
        )
    ]


@router.post("/readings", response_model=TemperatureReadingResponse, status_code=status.HTTP_201_CREATED)
def post_reading(
    payload: TemperatureReadingCreate,
    current_user: User = Depends(require_permissions("coldchain:write")),
    db: Session = Depends(get_db),
) -> TemperatureReadingResponse:
    return record_temperature_reading(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/alerts", response_model=list[TemperatureExcursionAlertResponse])
def get_alerts(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permissions("coldchain:read")),
    db: Session = Depends(get_db),
) -> list[TemperatureExcursionAlertResponse]:
    return [
        TemperatureExcursionAlertResponse.model_validate(a)
        for a in list_excursion_alerts(
            db, organization_id=current_user.organization_id, status_filter=status_filter
        )
    ]


@router.post("/alerts/{alert_id}/acknowledge", response_model=TemperatureExcursionAlertResponse)
def post_ack_alert(
    alert_id: str,
    current_user: User = Depends(require_permissions("coldchain:write")),
    db: Session = Depends(get_db),
) -> TemperatureExcursionAlertResponse:
    return acknowledge_excursion_alert(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        alert_id=alert_id,
    )


@router.get("/compliance-report", response_model=ColdChainComplianceReportResponse)
def get_compliance_report(
    current_user: User = Depends(require_permissions("coldchain:read")),
    db: Session = Depends(get_db),
) -> ColdChainComplianceReportResponse:
    return get_cold_chain_compliance_report(db, organization_id=current_user.organization_id)
