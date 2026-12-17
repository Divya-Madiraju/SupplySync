"""Pydantic schemas for Supply Chain Compliance Management."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ComplianceRuleCreate(BaseModel):
    rule_code: str = Field(min_length=2, max_length=48)
    title: str = Field(min_length=2, max_length=180)
    jurisdiction: str = Field(default="GLOBAL", max_length=64)
    category: str = Field(
        default="quality_system",
        pattern="^(environmental|labor|safety|quality_system|trade|data_security)$",
    )
    severity: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    description: Optional[str] = None


class ComplianceRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    rule_code: str
    title: str
    jurisdiction: str
    category: str
    severity: str
    description: Optional[str]
    is_active: bool
    created_at: datetime


class ComplianceChecklistCreate(BaseModel):
    rule_id: Optional[str] = None
    criterion_title: str = Field(min_length=2, max_length=180)
    passed: bool = True
    evidence_notes: Optional[str] = None


class ComplianceChecklistResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    profile_id: str
    rule_id: Optional[str]
    criterion_title: str
    passed: bool
    evidence_notes: Optional[str]
    evaluated_at: datetime


class ComplianceProfileCreate(BaseModel):
    supplier_id: str
    risk_classification: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    notes: Optional[str] = None


class ComplianceProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    supplier_id: str
    compliance_status: str
    risk_classification: str
    approval_status: str
    checklist_score: Decimal
    last_reviewed_at: Optional[datetime]
    notes: Optional[str]
    checklists: list[ComplianceChecklistResponse] = []
    created_at: datetime


class CertificationCreate(BaseModel):
    supplier_id: str
    certification_name: str = Field(min_length=2, max_length=120)
    issuing_body: str = Field(min_length=2, max_length=140)
    certificate_number: str = Field(min_length=2, max_length=80)
    issued_date: date
    expiry_date: date
    document_url: Optional[str] = Field(default=None, max_length=500)


class CertificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    supplier_id: str
    certification_name: str
    issuing_body: str
    certificate_number: str
    issued_date: date
    expiry_date: date
    verification_status: str
    document_url: Optional[str]
    created_at: datetime


class ExpiringCertificationAlert(BaseModel):
    certification_id: str
    supplier_id: str
    certification_name: str
    certificate_number: str
    expiry_date: date
    days_remaining: int


class RegulatoryDocumentCreate(BaseModel):
    supplier_id: Optional[str] = None
    product_id: Optional[str] = None
    document_type: str = Field(default="attestation", max_length=48)
    jurisdiction: str = Field(default="GLOBAL", max_length=64)
    title: str = Field(min_length=2, max_length=180)
    file_name: str = Field(min_length=1, max_length=255)
    file_url: Optional[str] = Field(default=None, max_length=500)
    expiry_date: Optional[date] = None


class RegulatoryDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    supplier_id: Optional[str]
    product_id: Optional[str]
    document_type: str
    jurisdiction: str
    title: str
    file_name: str
    file_url: Optional[str]
    expiry_date: Optional[date]
    status: str
    created_at: datetime


class SupplierAuditCreate(BaseModel):
    audit_number: Optional[str] = Field(default=None, max_length=50)
    supplier_id: str
    audit_type: str = Field(default="on_site", pattern="^(on_site|virtual|desk_review|follow_up)$")
    scheduled_date: date
    lead_auditor: str = Field(min_length=2, max_length=120)
    findings_summary: Optional[str] = None


class SupplierAuditUpdate(BaseModel):
    status: Optional[str] = Field(
        default=None, pattern="^(scheduled|in_progress|completed|cancelled)$"
    )
    completed_date: Optional[date] = None
    score: Optional[Decimal] = Field(default=None, ge=0, le=100)
    findings_summary: Optional[str] = None


class SupplierAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    audit_number: str
    supplier_id: str
    audit_type: str
    scheduled_date: date
    completed_date: Optional[date]
    lead_auditor: str
    score: Optional[Decimal]
    status: str
    findings_summary: Optional[str]
    created_at: datetime


class ComplianceViolationCreate(BaseModel):
    audit_id: Optional[str] = None
    supplier_id: str
    rule_id: Optional[str] = None
    severity: str = Field(default="high", pattern="^(low|medium|high|critical)$")
    description: str = Field(min_length=3, max_length=1000)
    corrective_action: Optional[str] = None
    due_date: Optional[date] = None


class ComplianceViolationUpdate(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(open|remediated|verified_closed)$")
    corrective_action: Optional[str] = None


class ComplianceViolationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    audit_id: Optional[str]
    supplier_id: str
    rule_id: Optional[str]
    severity: str
    description: str
    corrective_action: Optional[str]
    due_date: Optional[date]
    status: str
    created_at: datetime


class ComplianceDashboardSummary(BaseModel):
    total_profiles: int
    compliant_profiles: int
    non_compliant_profiles: int
    pending_profiles: int
    active_rules: int
    expiring_certifications_60d: int
    total_audits: int
    open_violations: int
    critical_violations: int
