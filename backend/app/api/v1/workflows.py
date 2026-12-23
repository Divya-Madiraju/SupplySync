"""Approval Workflow State Machine & Routing REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.workflows import (
    WorkflowCommentRequest,
    WorkflowDefinitionCreate,
    WorkflowDefinitionResponse,
    WorkflowInstanceCreate,
    WorkflowInstanceResponse,
    WorkflowTransitionRequest,
)
from app.services.contract_workflow_service import (
    get_contract_workflow,
    submit_contract_workflow,
    transition_contract_workflow,
)
from app.services.po_workflow_service import (
    get_purchase_order_workflow,
    submit_purchase_order_workflow,
    transition_purchase_order_workflow,
)
from app.services.workflow_service import (
    create_or_update_definition,
    get_workflow_instance,
    list_definitions,
    list_workflow_instances,
    start_workflow_instance,
    transition_workflow_instance,
)

router = APIRouter(prefix="/workflows")


@router.get("/definitions", response_model=list[WorkflowDefinitionResponse])
def get_workflow_definitions(
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> list[WorkflowDefinitionResponse]:
    return list_definitions(db, organization_id=current_user.organization_id)


@router.post(
    "/definitions",
    response_model=WorkflowDefinitionResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_workflow_definition(
    payload: WorkflowDefinitionCreate,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> WorkflowDefinitionResponse:
    return create_or_update_definition(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/instances", response_model=list[WorkflowInstanceResponse])
def get_workflow_instances(
    entity_type: str | None = Query(default=None),
    state: str | None = Query(default=None),
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> list[WorkflowInstanceResponse]:
    return list_workflow_instances(
        db,
        organization_id=current_user.organization_id,
        entity_type=entity_type,
        state=state,
    )


@router.post(
    "/instances",
    response_model=WorkflowInstanceResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_workflow_instance(
    payload: WorkflowInstanceCreate,
    current_user: User = Depends(require_permissions("automation:write")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return start_workflow_instance(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        entity_reference=payload.entity_reference,
        amount_snapshot=payload.amount_snapshot,
        comment=payload.comment,
    )


@router.get("/instances/{instance_id}", response_model=WorkflowInstanceResponse)
def get_workflow_detail(
    instance_id: str,
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return get_workflow_instance(
        db, organization_id=current_user.organization_id, instance_id=instance_id
    )


@router.post("/instances/{instance_id}/transition", response_model=WorkflowInstanceResponse)
def post_workflow_transition(
    instance_id: str,
    payload: WorkflowTransitionRequest,
    current_user: User = Depends(require_permissions("automation:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_workflow_instance(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        instance_id=instance_id,
        payload=payload,
    )


@router.get("/purchase-orders/{po_id}", response_model=WorkflowInstanceResponse)
def get_po_workflow(
    po_id: str,
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return get_purchase_order_workflow(db, organization_id=current_user.organization_id, po_id=po_id)


@router.post("/purchase-orders/{po_id}/submit", response_model=WorkflowInstanceResponse)
def submit_po_workflow(
    po_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return submit_purchase_order_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        po_id=po_id,
        comment=payload.comment if payload else None,
    )


@router.post("/purchase-orders/{po_id}/approve", response_model=WorkflowInstanceResponse)
def approve_po_workflow(
    po_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_purchase_order_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        po_id=po_id,
        action="approve",
        comment=payload.comment if payload else None,
    )


@router.post("/purchase-orders/{po_id}/reject", response_model=WorkflowInstanceResponse)
def reject_po_workflow(
    po_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_purchase_order_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        po_id=po_id,
        action="reject",
        comment=payload.comment if payload else None,
    )


@router.post("/purchase-orders/{po_id}/return", response_model=WorkflowInstanceResponse)
def return_po_workflow(
    po_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_purchase_order_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        po_id=po_id,
        action="return",
        comment=payload.comment if payload else None,
    )


@router.post("/purchase-orders/{po_id}/cancel", response_model=WorkflowInstanceResponse)
def cancel_po_workflow(
    po_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_purchase_order_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        po_id=po_id,
        action="cancel",
        comment=payload.comment if payload else None,
    )


@router.get("/contracts/{contract_id}", response_model=WorkflowInstanceResponse)
def get_contract_wf(
    contract_id: str,
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return get_contract_workflow(
        db, organization_id=current_user.organization_id, contract_id=contract_id
    )


@router.post("/contracts/{contract_id}/submit", response_model=WorkflowInstanceResponse)
def submit_contract_wf(
    contract_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return submit_contract_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        comment=payload.comment if payload else None,
    )


@router.post("/contracts/{contract_id}/approve", response_model=WorkflowInstanceResponse)
def approve_contract_wf(
    contract_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_contract_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        action="approve",
        comment=payload.comment if payload else None,
    )


@router.post("/contracts/{contract_id}/reject", response_model=WorkflowInstanceResponse)
def reject_contract_wf(
    contract_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_contract_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        action="reject",
        comment=payload.comment if payload else None,
    )


@router.post("/contracts/{contract_id}/return", response_model=WorkflowInstanceResponse)
def return_contract_wf(
    contract_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("contracts:read")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_contract_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        action="return",
        comment=payload.comment if payload else None,
    )


@router.post("/contracts/{contract_id}/cancel", response_model=WorkflowInstanceResponse)
def cancel_contract_wf(
    contract_id: str,
    payload: WorkflowCommentRequest | None = None,
    current_user: User = Depends(require_permissions("contracts:write")),
    db: Session = Depends(get_db),
) -> WorkflowInstanceResponse:
    return transition_contract_workflow(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        contract_id=contract_id,
        action="cancel",
        comment=payload.comment if payload else None,
    )
