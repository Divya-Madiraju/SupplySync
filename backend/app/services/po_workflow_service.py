"""Purchase Order approval workflow routing integrated with Procurement."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.workflows import WorkflowInstance
from app.schemas.workflows import WorkflowInstanceResponse, WorkflowTransitionRequest
from app.services.procurement_service import get_purchase_order
from app.services.workflow_service import (
    get_workflow_instance,
    start_workflow_instance,
    transition_workflow_instance,
)


def _latest_po_workflow_instance(
    db: Session, *, organization_id: str, po_id: str
) -> WorkflowInstance | None:
    return db.scalar(
        select(WorkflowInstance)
        .where(
            WorkflowInstance.organization_id == organization_id,
            WorkflowInstance.entity_type == "purchase_order",
            WorkflowInstance.entity_id == po_id,
        )
        .order_by(WorkflowInstance.created_at.desc())
    )


def get_purchase_order_workflow(
    db: Session, *, organization_id: str, po_id: str
) -> WorkflowInstanceResponse:
    get_purchase_order(db, organization_id=organization_id, po_id=po_id)
    inst = _latest_po_workflow_instance(db, organization_id=organization_id, po_id=po_id)
    if not inst:
        raise NotFoundError("No approval workflow found for this purchase order")
    return get_workflow_instance(db, organization_id=organization_id, instance_id=inst.id)


def submit_purchase_order_workflow(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    po_id: str,
    comment: str | None = None,
) -> WorkflowInstanceResponse:
    """Submit a draft purchase order into the approval workflow state machine."""
    po = get_purchase_order(db, organization_id=organization_id, po_id=po_id)
    if po.status not in {"draft", "pending_approval", "returned_for_revision"}:
        raise ValidationDomainError(
            f"Purchase order in status '{po.status}' cannot be submitted for approval"
        )

    inst_res = start_workflow_instance(
        db,
        organization_id=organization_id,
        actor=actor,
        entity_type="purchase_order",
        entity_id=po.id,
        entity_reference=po.po_number,
        amount_snapshot=po.total_amount,
        comment=comment,
        auto_commit=False,
    )
    po.status = "pending_approval"
    db.commit()
    return get_workflow_instance(db, organization_id=organization_id, instance_id=inst_res.id)


def transition_purchase_order_workflow(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    po_id: str,
    action: str,
    comment: str | None = None,
) -> WorkflowInstanceResponse:
    """Execute approve/reject/return/cancel on a purchase order and sync PO status."""
    po = get_purchase_order(db, organization_id=organization_id, po_id=po_id)
    inst = _latest_po_workflow_instance(db, organization_id=organization_id, po_id=po_id)
    if not inst:
        raise NotFoundError("No approval workflow found for this purchase order")

    res = transition_workflow_instance(
        db,
        organization_id=organization_id,
        actor=actor,
        instance_id=inst.id,
        payload=WorkflowTransitionRequest(action=action, comment=comment),
        auto_commit=False,
    )

    if res.current_state in {"pending_level_1", "pending_level_2"}:
        po.status = "pending_approval"
    elif res.current_state == "approved":
        po.status = "approved"
        po.approved_by_user_id = actor.id
        po.approved_at = utc_now()
    elif res.current_state == "rejected":
        po.status = "rejected"
    elif res.current_state == "returned_for_revision":
        po.status = "draft"
    elif res.current_state == "cancelled":
        po.status = "cancelled"

    db.commit()
    return get_workflow_instance(db, organization_id=organization_id, instance_id=res.id)
