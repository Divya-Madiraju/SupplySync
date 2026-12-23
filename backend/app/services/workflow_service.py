"""Explicit Approval Workflow State Machine engine with RBAC & immutable audit trail."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AuthorizationError, NotFoundError, ValidationDomainError
from app.core.logging import correlation_id_ctx
from app.core.security import get_user_permission_codes
from app.models.auth import User
from app.models.workflows import WorkflowDefinition, WorkflowInstance, WorkflowStepAction
from app.schemas.workflows import (
    WorkflowDefinitionCreate,
    WorkflowDefinitionResponse,
    WorkflowInstanceResponse,
    WorkflowStepActionResponse,
    WorkflowTransitionRequest,
)
from app.services.auth_service import record_audit_event
from app.services.notification_service import emit_notification

TERMINAL_STATES = {"approved", "rejected", "cancelled"}


def _def_to_response(row: WorkflowDefinition) -> WorkflowDefinitionResponse:
    return WorkflowDefinitionResponse(
        id=row.id,
        organization_id=row.organization_id,
        entity_type=row.entity_type,
        name=row.name,
        min_amount_for_two_step=row.min_amount_for_two_step,
        level1_permission=row.level1_permission,
        level2_permission=row.level2_permission,
        require_distinct_approvers=row.require_distinct_approvers,
        is_active=row.is_active,
        created_at=row.created_at,
    )


def _inst_to_response(row: WorkflowInstance) -> WorkflowInstanceResponse:
    return WorkflowInstanceResponse(
        id=row.id,
        organization_id=row.organization_id,
        definition_id=row.definition_id,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        entity_reference=row.entity_reference,
        requested_by_user_id=row.requested_by_user_id,
        current_state=row.current_state,
        required_levels=row.required_levels,
        current_level=row.current_level,
        amount_snapshot=row.amount_snapshot,
        last_actor_user_id=row.last_actor_user_id,
        correlation_id=row.correlation_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
        actions=[
            WorkflowStepActionResponse(
                id=a.id,
                instance_id=a.instance_id,
                step_level=a.step_level,
                action=a.action,
                from_state=a.from_state,
                to_state=a.to_state,
                actor_user_id=a.actor_user_id,
                comment=a.comment,
                correlation_id=a.correlation_id,
                created_at=a.created_at,
            )
            for a in row.actions
        ],
    )


def get_or_create_definition(
    db: Session, *, organization_id: str, entity_type: str
) -> WorkflowDefinition:
    row = db.scalar(
        select(WorkflowDefinition).where(
            WorkflowDefinition.organization_id == organization_id,
            WorkflowDefinition.entity_type == entity_type,
            WorkflowDefinition.is_active.is_(True),
        )
    )
    if row is None:
        perm = "procurement:approve" if entity_type == "purchase_order" else "contracts:approve"
        row = WorkflowDefinition(
            organization_id=organization_id,
            entity_type=entity_type,
            name=f"Default {entity_type.replace('_', ' ').title()} Approval Policy",
            min_amount_for_two_step=Decimal("25000.00"),
            level1_permission=perm,
            level2_permission="workflows:approve",
            require_distinct_approvers=False,
            is_active=True,
        )
        db.add(row)
        db.flush()
    return row


def create_or_update_definition(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: WorkflowDefinitionCreate,
) -> WorkflowDefinitionResponse:
    existing = db.scalars(
        select(WorkflowDefinition).where(
            WorkflowDefinition.organization_id == organization_id,
            WorkflowDefinition.entity_type == payload.entity_type,
            WorkflowDefinition.is_active.is_(True),
        )
    ).all()
    if payload.is_active:
        for ex in existing:
            ex.is_active = False

    row = WorkflowDefinition(
        organization_id=organization_id,
        entity_type=payload.entity_type,
        name=payload.name.strip(),
        min_amount_for_two_step=payload.min_amount_for_two_step,
        level1_permission=payload.level1_permission,
        level2_permission=payload.level2_permission,
        require_distinct_approvers=payload.require_distinct_approvers,
        is_active=payload.is_active,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="workflows.definition.configured",
        entity_type="workflow_definition",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return _def_to_response(row)


def list_definitions(db: Session, *, organization_id: str) -> list[WorkflowDefinitionResponse]:
    rows = db.scalars(
        select(WorkflowDefinition)
        .where(WorkflowDefinition.organization_id == organization_id)
        .order_by(WorkflowDefinition.created_at.desc())
    ).all()
    return [_def_to_response(r) for r in rows]


def start_workflow_instance(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    entity_type: str,
    entity_id: str,
    entity_reference: str,
    amount_snapshot: Decimal,
    comment: str | None = None,
    auto_commit: bool = True,
) -> WorkflowInstanceResponse:
    """Initialize or re-submit a WorkflowInstance for approval."""
    defn = get_or_create_definition(db, organization_id=organization_id, entity_type=entity_type)
    req_levels = 2 if amount_snapshot >= defn.min_amount_for_two_step else 1
    corr_id = correlation_id_ctx.get()

    existing = db.scalar(
        select(WorkflowInstance)
        .where(
            WorkflowInstance.organization_id == organization_id,
            WorkflowInstance.entity_type == entity_type,
            WorkflowInstance.entity_id == entity_id,
        )
        .options(selectinload(WorkflowInstance.actions))
    )
    if existing is not None:
        if existing.current_state in TERMINAL_STATES:
            raise ValidationDomainError(
                f"Workflow for {entity_type} '{entity_reference}' is already finalized in '{existing.current_state}'"
            )
        if existing.current_state in {"pending_level_1", "pending_level_2"}:
            return _inst_to_response(existing)
        prev = existing.current_state
        existing.current_state = "pending_level_1"
        existing.current_level = 1
        existing.required_levels = req_levels
        existing.amount_snapshot = amount_snapshot
        existing.last_actor_user_id = actor.id
        inst = existing
    else:
        prev = "draft"
        inst = WorkflowInstance(
            organization_id=organization_id,
            definition_id=defn.id,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_reference=entity_reference,
            requested_by_user_id=actor.id,
            current_state="pending_level_1",
            required_levels=req_levels,
            current_level=1,
            amount_snapshot=amount_snapshot,
            last_actor_user_id=actor.id,
            correlation_id=corr_id,
        )
        db.add(inst)
        db.flush()

    db.add(
        WorkflowStepAction(
            organization_id=organization_id,
            instance_id=inst.id,
            step_level=1,
            action="submitted",
            from_state=prev,
            to_state="pending_level_1",
            actor_user_id=actor.id,
            comment=comment or "Submitted for approval routing",
            correlation_id=corr_id,
        )
    )
    emit_notification(
        db,
        organization_id=organization_id,
        domain="workflow",
        severity="info",
        title=f"Approval Required: {entity_reference}",
        message=f"{entity_type.replace('_', ' ').title()} {entity_reference} (${amount_snapshot}) awaits Level 1 approval.",
        channels=["in_app"],
        metadata={"workflow_instance_id": inst.id, "entity_type": entity_type, "entity_id": entity_id},
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="workflows.instance.submitted",
        entity_type=entity_type,
        entity_id=entity_id,
        details={"instance_id": inst.id, "required_levels": req_levels},
    )
    if auto_commit:
        db.commit()
    else:
        db.flush()
    return get_workflow_instance(db, organization_id=organization_id, instance_id=inst.id)


def transition_workflow_instance(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    instance_id: str,
    payload: WorkflowTransitionRequest,
    auto_commit: bool = True,
) -> WorkflowInstanceResponse:
    """Apply explicit state machine transition with RBAC & distinct-approver verification."""
    inst = db.scalar(
        select(WorkflowInstance)
        .where(
            WorkflowInstance.id == instance_id,
            WorkflowInstance.organization_id == organization_id,
        )
        .options(selectinload(WorkflowInstance.actions))
    )
    if not inst:
        raise NotFoundError("Workflow instance not found")

    if inst.current_state in TERMINAL_STATES:
        raise ValidationDomainError(
            f"Workflow is in terminal state '{inst.current_state}' and cannot transition"
        )

    defn = (
        db.scalar(select(WorkflowDefinition).where(WorkflowDefinition.id == inst.definition_id))
        if inst.definition_id
        else None
    )
    perms = get_user_permission_codes(actor)

    prev_state = inst.current_state
    act = payload.action
    corr_id = correlation_id_ctx.get()

    if act == "submit":
        if prev_state not in {"draft", "returned_for_revision"}:
            raise ValidationDomainError(f"Cannot submit workflow from state '{prev_state}'")
        next_state = "pending_level_1"
        inst.current_level = 1
        step_lvl = 1
    elif act == "approve":
        if prev_state not in {"pending_level_1", "pending_level_2"}:
            raise ValidationDomainError(f"Cannot approve workflow from state '{prev_state}'")
        needed_perm = (
            defn.level1_permission
            if (defn and prev_state == "pending_level_1")
            else (defn.level2_permission if defn else "workflows:approve")
        )
        if not actor.is_org_admin and needed_perm not in perms and "workflows:approve" not in perms:
            raise AuthorizationError(f"Missing approval permission '{needed_perm}'")
        if defn and defn.require_distinct_approvers and inst.requested_by_user_id == actor.id:
            raise AuthorizationError("Segregation of duties forbids self-approval of submitted workflow")

        step_lvl = inst.current_level
        if prev_state == "pending_level_1" and inst.required_levels >= 2:
            next_state = "pending_level_2"
            inst.current_level = 2
        else:
            next_state = "approved"
    elif act in {"reject", "return"}:
        if prev_state not in {"pending_level_1", "pending_level_2"}:
            raise ValidationDomainError(f"Cannot {act} workflow from state '{prev_state}'")
        if not actor.is_org_admin and "workflows:approve" not in perms and "procurement:approve" not in perms and "contracts:approve" not in perms:
            raise AuthorizationError("Missing approval authority to reject or return workflow")
        step_lvl = inst.current_level
        next_state = "rejected" if act == "reject" else "returned_for_revision"
    elif act == "cancel":
        step_lvl = inst.current_level
        next_state = "cancelled"
    else:
        raise ValidationDomainError(f"Unsupported workflow action '{act}'")

    inst.current_state = next_state
    inst.last_actor_user_id = actor.id
    db.add(
        WorkflowStepAction(
            organization_id=organization_id,
            instance_id=inst.id,
            step_level=step_lvl,
            action=act if act != "return" else "returned",
            from_state=prev_state,
            to_state=next_state,
            actor_user_id=actor.id,
            comment=payload.comment,
            correlation_id=corr_id,
        )
    )
    emit_notification(
        db,
        organization_id=organization_id,
        domain="workflow",
        severity="warning" if next_state == "rejected" else "info",
        title=f"Workflow {next_state.replace('_', ' ').title()}: {inst.entity_reference}",
        message=f"{inst.entity_type} {inst.entity_reference} moved from {prev_state} to {next_state}.",
        recipient_user_id=inst.requested_by_user_id,
        channels=["in_app"],
        metadata={"workflow_instance_id": inst.id, "to_state": next_state},
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action=f"workflows.instance.{act}",
        entity_type=inst.entity_type,
        entity_id=inst.entity_id,
        details={"instance_id": inst.id, "from_state": prev_state, "to_state": next_state},
    )
    if auto_commit:
        db.commit()
    else:
        db.flush()
    return get_workflow_instance(db, organization_id=organization_id, instance_id=inst.id)


def get_workflow_instance(
    db: Session, *, organization_id: str, instance_id: str
) -> WorkflowInstanceResponse:
    inst = db.scalar(
        select(WorkflowInstance)
        .where(
            WorkflowInstance.id == instance_id,
            WorkflowInstance.organization_id == organization_id,
        )
        .options(selectinload(WorkflowInstance.actions))
    )
    if not inst:
        raise NotFoundError("Workflow instance not found")
    return _inst_to_response(inst)


def list_workflow_instances(
    db: Session,
    *,
    organization_id: str,
    entity_type: str | None = None,
    state: str | None = None,
) -> list[WorkflowInstanceResponse]:
    stmt = (
        select(WorkflowInstance)
        .where(WorkflowInstance.organization_id == organization_id)
        .options(selectinload(WorkflowInstance.actions))
    )
    if entity_type:
        stmt = stmt.where(WorkflowInstance.entity_type == entity_type)
    if state:
        stmt = stmt.where(WorkflowInstance.current_state == state)
    rows = db.scalars(stmt.order_by(WorkflowInstance.updated_at.desc()).limit(100)).all()
    return [_inst_to_response(r) for r in rows]
