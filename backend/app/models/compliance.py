"""Supply Chain Compliance ORM models: rules, supplier profiles, and checklists."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class ComplianceRule(Base, TimestampMixin, TenantMixin):
    """Configurable tenant-defined regulatory or operational compliance rule."""

    __tablename__ = "compliance_rules"
    __table_args__ = (
        UniqueConstraint("organization_id", "rule_code", name="uq_comp_rule_org_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    rule_code: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(64), nullable=False, default="GLOBAL")
    category: Mapped[str] = mapped_column(String(48), nullable=False, default="quality_system")
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="medium")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class SupplierComplianceProfile(Base, TimestampMixin, TenantMixin):
    """Compliance assessment and risk posture for a registered supplier."""

    __tablename__ = "supplier_compliance_profiles"
    __table_args__ = (
        UniqueConstraint("organization_id", "supplier_id", name="uq_comp_profile_org_sup"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    supplier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    compliance_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_review")
    risk_classification: Mapped[str] = mapped_column(String(24), nullable=False, default="medium")
    approval_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    checklist_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    last_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    checklists: Mapped[list["ComplianceChecklistRecord"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )


class ComplianceChecklistRecord(Base, TenantMixin):
    """Checklist evaluation item linking a SupplierComplianceProfile to a ComplianceRule."""

    __tablename__ = "compliance_checklists"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("supplier_compliance_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("compliance_rules.id", ondelete="SET NULL"), nullable=True
    )
    criterion_title: Mapped[str] = mapped_column(String(180), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    evidence_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    profile: Mapped["SupplierComplianceProfile"] = relationship(back_populates="checklists")
