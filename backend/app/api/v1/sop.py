"""Sales & Operations Planning (S&OP) Scenario Simulator REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.sop import ScenarioComparisonResponse, ScenarioCreate, ScenarioResponse
from app.services.sop_scenario_service import (
    compare_scenarios,
    create_scenario,
    delete_scenario,
    execute_scenario,
    get_scenario,
    list_scenarios,
)

router = APIRouter(prefix="/sop")


@router.get("/scenarios", response_model=list[ScenarioResponse])
def get_scenarios(
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> list[ScenarioResponse]:
    return list_scenarios(db, organization_id=current_user.organization_id)


@router.post("/scenarios", response_model=ScenarioResponse, status_code=status.HTTP_201_CREATED)
def post_scenario(
    payload: ScenarioCreate,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> ScenarioResponse:
    return create_scenario(
        db, organization_id=current_user.organization_id, actor=current_user, payload=payload
    )


@router.get("/scenarios/compare", response_model=ScenarioComparisonResponse)
def get_scenario_comparison(
    ids: str = Query(min_length=1, description="Comma-separated scenario IDs"),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> ScenarioComparisonResponse:
    id_list = [i.strip() for i in ids.split(",") if i.strip()]
    return compare_scenarios(db, organization_id=current_user.organization_id, scenario_ids=id_list)


@router.get("/scenarios/{scenario_id}", response_model=ScenarioResponse)
def get_scenario_detail(
    scenario_id: str,
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> ScenarioResponse:
    return get_scenario(db, organization_id=current_user.organization_id, scenario_id=scenario_id)


@router.post("/scenarios/{scenario_id}/execute", response_model=ScenarioResponse)
def post_execute_scenario(
    scenario_id: str,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> ScenarioResponse:
    return execute_scenario(
        db, organization_id=current_user.organization_id, actor=current_user, scenario_id=scenario_id
    )


@router.delete("/scenarios/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_scenario(
    scenario_id: str,
    current_user: User = Depends(require_permissions("analytics:write")),
    db: Session = Depends(get_db),
) -> Response:
    delete_scenario(
        db, organization_id=current_user.organization_id, actor=current_user, scenario_id=scenario_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
