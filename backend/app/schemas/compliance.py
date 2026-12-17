"""Pydantic schemas for Supply Chain Compliance Management."""

from __future__ import annotations

from datetime import datetime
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
