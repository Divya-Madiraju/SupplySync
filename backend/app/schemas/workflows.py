"""Pydantic schemas for Approval Workflow Definitions, Instances & State Transitions."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field


class WorkflowDefinitionCreate(BaseModel):
    entity_type: Literal["purchase_order", "supplier_contract"]
    name: str = Field(min_length=2, max_length=160)
    min_amount_for_two_step: Decimal = Field(default=Decimal("25000.00"), ge=0)
    level1_permission: str = Field(default="workflows:approve", max_length=64)
    level2_permission: str = Field(default="workflows:approve", max_length=64)
    require_distinct_approvers: bool = False
    is_active: bool = True


class WorkflowDefinitionResponse(BaseModel):
    id: str
    organization_id: str
    entity_type: str
    name: str
    min_amount_for_two_step: Decimal
    level1_permission: str
    level2_permission: str
    require_distinct_approvers: bool
    is_active: bool
    created_at: datetime


class WorkflowStepActionResponse(BaseModel):
    id: str
    instance_id: str
    step_level: int
    action: str
    from_state: str
    to_state: str
    actor_user_id: Optional[str]
    comment: Optional[str]
    correlation_id: Optional[str]
    created_at: datetime


class WorkflowInstanceCreate(BaseModel):
    entity_type: Literal["purchase_order", "supplier_contract"]
    entity_id: str
    entity_reference: str = Field(min_length=1, max_length=80)
    amount_snapshot: Decimal = Field(default=Decimal("0.00"), ge=0)
    comment: Optional[str] = None


class WorkflowTransitionRequest(BaseModel):
    action: Literal["submit", "approve", "reject", "return", "cancel"]
    comment: Optional[str] = None


class WorkflowCommentRequest(BaseModel):
    comment: Optional[str] = Field(default=None, max_length=500)


class WorkflowInstanceResponse(BaseModel):
    id: str
    organization_id: str
    definition_id: Optional[str]
    entity_type: str
    entity_id: str
    entity_reference: str
    requested_by_user_id: Optional[str]
    current_state: str
    required_levels: int
    current_level: int
    amount_snapshot: Decimal
    last_actor_user_id: Optional[str]
    correlation_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    actions: list[WorkflowStepActionResponse] = Field(default_factory=list)
