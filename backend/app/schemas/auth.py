"""Pydantic schemas for authentication, organizations, roles, and audit logs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrganizationRegisterRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=160)
    organization_slug: str = Field(min_length=2, max_length=100, pattern="^[a-z0-9-]+$")
    industry: Optional[str] = Field(default=None, max_length=100)
    country: str = Field(default="United States", max_length=80)
    base_currency: str = Field(default="USD", min_length=3, max_length=3)
    timezone: str = Field(default="UTC", max_length=64)
    admin_full_name: str = Field(min_length=2, max_length=140)
    admin_email: EmailStr
    admin_password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    organization_slug: Optional[str] = Field(default=None, max_length=100)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    industry: Optional[str]
    country: str
    base_currency: str
    timezone: str
    subscription_tier: str
    is_active: bool
    created_at: datetime


class OrganizationUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    industry: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=80)
    base_currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    timezone: Optional[str] = Field(default=None, max_length=64)


class PermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    module: str
    description: str


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    name: str
    description: Optional[str]
    is_system: bool
    permissions: list[PermissionResponse] = []


class RoleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=255)
    permission_codes: list[str] = Field(default_factory=list)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    email: EmailStr
    full_name: str
    job_title: Optional[str]
    is_active: bool
    is_org_admin: bool
    last_login_at: Optional[datetime]
    created_at: datetime
    roles: list[RoleResponse] = []


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=140)
    password: str = Field(min_length=8, max_length=128)
    job_title: Optional[str] = Field(default=None, max_length=100)
    is_org_admin: bool = False
    role_ids: list[str] = Field(default_factory=list)


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=140)
    job_title: Optional[str] = Field(default=None, max_length=100)
    is_active: Optional[bool] = None
    is_org_admin: Optional[bool] = None
    role_ids: Optional[list[str]] = None


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
    organization: OrganizationResponse
    permissions: list[str]


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    actor_user_id: Optional[str]
    action: str
    entity_type: str
    entity_id: Optional[str]
    details: Optional[dict[str, Any]]
    ip_address: Optional[str]
    notes: Optional[str] = None
    created_at: datetime


class AuditCountBreakdown(BaseModel):
    key: str
    count: int


class AuditActorSummary(BaseModel):
    actor_user_id: Optional[str]
    event_count: int


class AuditRetentionSummary(BaseModel):
    organization_id: str
    retention_policy_days: int
    immutability_mode: str
    oldest_event_at: Optional[datetime]
    newest_event_at: Optional[datetime]
    total_events: int
    events_within_retention: int


class AuditAnalyticsResponse(BaseModel):
    total_events: int
    events_last_24h: int
    events_last_7d: int
    events_last_30d: int
    retention: AuditRetentionSummary
    actions_breakdown: list[AuditCountBreakdown]
    entity_types_breakdown: list[AuditCountBreakdown]
    top_actors: list[AuditActorSummary]
