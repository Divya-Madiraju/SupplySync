"""Supply Chain Compliance ORM models: rules, supplier profiles, and checklists."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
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


class SupplierCertification(Base, TimestampMixin, TenantMixin):
    """Supplier compliance certification (ISO, GDP, SOC2, FairTrade, etc.) with expiry."""

    __tablename__ = "supplier_certifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    supplier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    certification_name: Mapped[str] = mapped_column(String(120), nullable=False)
    issuing_body: Mapped[str] = mapped_column(String(140), nullable=False)
    certificate_number: Mapped[str] = mapped_column(String(80), nullable=False)
    issued_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="verified")
    document_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class RegulatoryDocument(Base, TimestampMixin, TenantMixin):
    """Regulatory filing, SDS, or attestation linked to a supplier or product."""

    __tablename__ = "regulatory_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    product_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    document_type: Mapped[str] = mapped_column(String(48), nullable=False, default="attestation")
    jurisdiction: Mapped[str] = mapped_column(String(64), nullable=False, default="GLOBAL")
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")


class SupplierAudit(Base, TimestampMixin, TenantMixin):
    """Scheduled or completed supplier compliance audit record."""

    __tablename__ = "supplier_audits"
    __table_args__ = (
        UniqueConstraint("organization_id", "audit_number", name="uq_sup_audit_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    audit_number: Mapped[str] = mapped_column(String(50), nullable=False)
    supplier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    audit_type: Mapped[str] = mapped_column(String(32), nullable=False, default="on_site")
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    completed_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    lead_auditor: Mapped[str] = mapped_column(String(120), nullable=False)
    score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="scheduled")
    findings_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class ComplianceViolation(Base, TimestampMixin, TenantMixin):
    """Compliance violation finding and corrective action remediation tracker."""

    __tablename__ = "compliance_violations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    audit_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("supplier_audits.id", ondelete="SET NULL"), nullable=True, index=True
    )
    supplier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("compliance_rules.id", ondelete="SET NULL"), nullable=True
    )
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="high")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    corrective_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
