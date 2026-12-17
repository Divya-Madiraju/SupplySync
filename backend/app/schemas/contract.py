"""Pydantic schemas for Contract Lifecycle Management."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ContractCreate(BaseModel):
    supplier_id: str
    contract_number: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=180)
    category: str = Field(
        default="master_supply",
        pattern="^(master_supply|sla_agreement|freight_rate|nda|consignment|service)$",
    )
    start_date: date
    end_date: date
    contract_value: Decimal = Field(default=Decimal("0.00"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    sla_on_time_target_pct: Decimal = Field(default=Decimal("95.00"), ge=0, le=100)
    renewal_notice_days: int = Field(default=30, ge=0, le=365)
    auto_renew: bool = False
    risk_level: str = Field(default="low", pattern="^(low|medium|high|critical)$")
    terms_summary: Optional[str] = None


class ContractUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=180)
    category: Optional[str] = Field(
        default=None,
        pattern="^(master_supply|sla_agreement|freight_rate|nda|consignment|service)$",
    )
    end_date: Optional[date] = None
    contract_value: Optional[Decimal] = Field(default=None, ge=0)
    sla_on_time_target_pct: Optional[Decimal] = Field(default=None, ge=0, le=100)
    renewal_notice_days: Optional[int] = Field(default=None, ge=0, le=365)
    auto_renew: Optional[bool] = None
    risk_level: Optional[str] = Field(default=None, pattern="^(low|medium|high|critical)$")
    status: Optional[str] = Field(
        default=None, pattern="^(draft|active|expiring_soon|expired|terminated|renewed)$"
    )
    terms_summary: Optional[str] = None


class ContractVersionCreate(BaseModel):
    change_summary: str = Field(min_length=3, max_length=240)
    terms_text: Optional[str] = None


class ContractVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contract_id: str
    version_number: int
    change_summary: str
    terms_text: Optional[str]
    created_by_user_id: Optional[str]
    created_at: datetime


class ContractDocumentCreate(BaseModel):
    document_type: str = Field(
        default="msa", pattern="^(msa|sla|amendment|compliance_annex|insurance|other)$"
    )
    title: str = Field(min_length=2, max_length=180)
    file_name: str = Field(min_length=1, max_length=255)
    file_url: Optional[str] = Field(default=None, max_length=500)
    checksum_sha256: Optional[str] = Field(default=None, max_length=64)


class ContractDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contract_id: str
    document_type: str
    title: str
    file_name: str
    file_url: Optional[str]
    checksum_sha256: Optional[str]
    created_at: datetime


class ContractAuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contract_id: str
    event_type: str
    actor_user_id: Optional[str]
    summary: str
    occurred_at: datetime


class ContractResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    supplier_id: str
    contract_number: str
    title: str
    category: str
    version_number: int
    start_date: date
    end_date: date
    contract_value: Decimal
    currency: str
    sla_on_time_target_pct: Decimal
    status: str
    approval_status: str
    approved_by_user_id: Optional[str]
    approved_at: Optional[datetime]
    renewal_notice_days: int
    auto_renew: bool
    risk_level: str
    parent_contract_id: Optional[str]
    terms_summary: Optional[str]
    created_at: datetime
    updated_at: datetime


class ContractApprovalDecision(BaseModel):
    decision_notes: Optional[str] = Field(default=None, max_length=500)


class ContractRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ContractDetailResponse(ContractResponse):
    versions: list[ContractVersionResponse] = []
    documents: list[ContractDocumentResponse] = []
    audit_events: list[ContractAuditEventResponse] = []
