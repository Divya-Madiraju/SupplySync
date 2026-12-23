"""ORM models for Approval Workflow Definitions, Instances, and Immutable Step Actions."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class WorkflowDefinition(Base, TimestampMixin, TenantMixin):
    """Configurable approval routing policy per entity type and spend threshold."""

    __tablename__ = "workflow_definitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    min_amount_for_two_step: Mapped[Decimal] = mapped_column(
        Numeric(16, 2), nullable=False, default=Decimal("25000.00")
    )
    level1_permission: Mapped[str] = mapped_column(
        String(64), nullable=False, default="workflows:approve"
    )
    level2_permission: Mapped[str] = mapped_column(
        String(64), nullable=False, default="workflows:approve"
    )
    require_distinct_approvers: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class WorkflowInstance(Base, TimestampMixin, TenantMixin):
    """Tracked explicit approval workflow state machine instance for a domain entity."""

    __tablename__ = "workflow_instances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    definition_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("workflow_definitions.id", ondelete="SET NULL"), nullable=True
    )
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    entity_reference: Mapped[str] = mapped_column(String(80), nullable=False)
    requested_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    current_state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_level_1", index=True
    )
    required_levels: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    amount_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(16, 2), nullable=False, default=Decimal("0.00")
    )
    last_actor_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    correlation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    actions: Mapped[list["WorkflowStepAction"]] = relationship(
        back_populates="instance",
        cascade="all, delete-orphan",
        order_by="WorkflowStepAction.created_at",
    )


class WorkflowStepAction(Base, TenantMixin):
    """Immutable state transition log entry for a WorkflowInstance."""

    __tablename__ = "workflow_step_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    instance_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_instances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    from_state: Mapped[str] = mapped_column(String(32), nullable=False)
    to_state: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    instance: Mapped["WorkflowInstance"] = relationship(back_populates="actions")
