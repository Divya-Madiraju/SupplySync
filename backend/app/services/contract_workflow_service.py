"""Supplier Contract approval workflow routing integrated with Contract Lifecycle Management."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.workflows import WorkflowInstance
from app.schemas.workflows import WorkflowInstanceResponse, WorkflowTransitionRequest
from app.services.contract_service import _record_contract_event, get_contract
from app.services.workflow_service import (
    get_workflow_instance,
    start_workflow_instance,
    transition_workflow_instance,
)


def _latest_contract_workflow_instance(
    db: Session, *, organization_id: str, contract_id: str
) -> WorkflowInstance | None:
    return db.scalar(
        select(WorkflowInstance)
        .where(
            WorkflowInstance.organization_id == organization_id,
            WorkflowInstance.entity_type == "supplier_contract",
            WorkflowInstance.entity_id == contract_id,
        )
        .order_by(WorkflowInstance.created_at.desc())
    )


def get_contract_workflow(
    db: Session, *, organization_id: str, contract_id: str
) -> WorkflowInstanceResponse:
    get_contract(db, organization_id=organization_id, contract_id=contract_id)
    inst = _latest_contract_workflow_instance(
        db, organization_id=organization_id, contract_id=contract_id
    )
    if not inst:
        raise NotFoundError("No approval workflow found for this supplier contract")
    return get_workflow_instance(db, organization_id=organization_id, instance_id=inst.id)


def submit_contract_workflow(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    comment: str | None = None,
) -> WorkflowInstanceResponse:
    """Submit a draft or rejected supplier contract into the multi-level approval engine."""
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    if contract.approval_status not in {"draft", "rejected"}:
        raise ValidationDomainError(
            f"Contract in approval_status '{contract.approval_status}' cannot be submitted"
        )

    inst_res = start_workflow_instance(
        db,
        organization_id=organization_id,
        actor=actor,
        entity_type="supplier_contract",
        entity_id=contract.id,
        entity_reference=contract.contract_number,
        amount_snapshot=contract.contract_value,
        comment=comment,
        auto_commit=False,
    )
    contract.approval_status = "pending_approval"
    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type="workflow_submitted",
        summary=f"Workflow {inst_res.id} submitted v{contract.version_number} for {inst_res.required_levels}-level approval",
    )
    db.commit()
    return get_workflow_instance(db, organization_id=organization_id, instance_id=inst_res.id)


def transition_contract_workflow(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    contract_id: str,
    action: str,
    comment: str | None = None,
) -> WorkflowInstanceResponse:
    """Execute approve/reject/return/cancel on a supplier contract and sync contract status."""
    contract = get_contract(db, organization_id=organization_id, contract_id=contract_id)
    inst = _latest_contract_workflow_instance(
        db, organization_id=organization_id, contract_id=contract_id
    )
    if not inst:
        raise NotFoundError("No approval workflow found for this supplier contract")

    res = transition_workflow_instance(
        db,
        organization_id=organization_id,
        actor=actor,
        instance_id=inst.id,
        payload=WorkflowTransitionRequest(action=action, comment=comment),
        auto_commit=False,
    )

    if res.current_state in {"pending_level_1", "pending_level_2"}:
        contract.approval_status = "pending_approval"
    elif res.current_state == "approved":
        contract.approval_status = "approved"
        contract.status = "active"
        contract.approved_by_user_id = actor.id
        contract.approved_at = utc_now()
    elif res.current_state == "rejected":
        contract.approval_status = "rejected"
    elif res.current_state in {"returned_for_revision", "cancelled"}:
        contract.approval_status = "draft"

    _record_contract_event(
        db,
        organization_id=organization_id,
        contract_id=contract.id,
        actor_user_id=actor.id,
        event_type=f"workflow_{res.current_state}",
        summary=f"Workflow action '{action}' transitioned contract to {res.current_state}"
        + (f": {comment}" if comment else ""),
    )
    db.commit()
    return get_workflow_instance(db, organization_id=organization_id, instance_id=res.id)
