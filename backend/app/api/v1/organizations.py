"""Organization, user, RBAC role, and audit log endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams, paginate_select
from app.core.security import require_permissions
from app.models.auth import Permission, Role, User
from app.schemas.auth import (
    AuditAnalyticsResponse,
    AuditLogResponse,
    OrganizationResponse,
    OrganizationUpdateRequest,
    PermissionResponse,
    RoleCreateRequest,
    RoleResponse,
    UserCreateRequest,
    UserResponse,
    UserUpdateRequest,
)
from app.services.audit_explorer_service import (
    export_audit_logs_csv,
    get_audit_analytics,
    get_audit_log_detail,
    list_audit_logs_filtered,
)
from app.services.auth_service import (
    create_custom_role,
    create_organization_user,
    ensure_system_permissions,
    update_current_organization,
    update_organization_user,
)

router = APIRouter(prefix="/organizations")


@router.get("/current", response_model=OrganizationResponse)
def get_current_organization(
    current_user: User = Depends(require_permissions("org:read")),
) -> OrganizationResponse:
    return current_user.organization


@router.patch("/current", response_model=OrganizationResponse)
def patch_current_organization(
    payload: OrganizationUpdateRequest,
    current_user: User = Depends(require_permissions("org:write")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    return update_current_organization(
        db,
        organization=current_user.organization,
        actor=current_user,
        payload=payload,
    )


@router.get("/users", response_model=PaginatedResponse[UserResponse])
def list_users(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("users:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserResponse]:
    stmt = (
        select(User)
        .where(User.organization_id == current_user.organization_id)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .order_by(User.created_at.desc())
    )
    rows, meta = paginate_select(db, stmt, pagination)
    return PaginatedResponse[UserResponse](
        items=[UserResponse.model_validate(u) for u in rows],
        meta=meta,
    )


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    current_user: User = Depends(require_permissions("users:write")),
    db: Session = Depends(get_db),
) -> UserResponse:
    return create_organization_user(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.patch("/users/{user_id}", response_model=UserResponse)
def patch_user(
    user_id: str,
    payload: UserUpdateRequest,
    current_user: User = Depends(require_permissions("users:write")),
    db: Session = Depends(get_db),
) -> UserResponse:
    return update_organization_user(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        user_id=user_id,
        payload=payload,
    )


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(
    current_user: User = Depends(require_permissions("users:read")),
    db: Session = Depends(get_db),
) -> list[RoleResponse]:
    roles = (
        db.execute(
            select(Role)
            .where(Role.organization_id == current_user.organization_id)
            .options(selectinload(Role.permissions))
            .order_by(Role.name.asc())
        )
        .scalars()
        .all()
    )
    return [RoleResponse.model_validate(r) for r in roles]


@router.post("/roles", response_model=RoleResponse, status_code=status.HTTP_201_CREATED)
def create_role(
    payload: RoleCreateRequest,
    current_user: User = Depends(require_permissions("users:write")),
    db: Session = Depends(get_db),
) -> RoleResponse:
    return create_custom_role(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/permissions", response_model=list[PermissionResponse])
def list_permissions(
    current_user: User = Depends(require_permissions("users:read")),
    db: Session = Depends(get_db),
) -> list[PermissionResponse]:
    ensure_system_permissions(db)
    db.commit()
    perms = db.execute(select(Permission).order_by(Permission.module, Permission.code)).scalars().all()
    return [PermissionResponse.model_validate(p) for p in perms]


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogResponse])
def get_audit_logs(
    action: str | None = Query(default=None),
    actor_user_id: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("audit:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogResponse]:
    rows, meta = list_audit_logs_filtered(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        action=action,
        actor_user_id=actor_user_id,
        entity_type=entity_type,
        start_date=start_date,
        end_date=end_date,
        search=q,
    )
    return PaginatedResponse[AuditLogResponse](
        items=[AuditLogResponse.model_validate(item) for item in rows],
        meta=meta,
    )


@router.get("/audit-logs/analytics", response_model=AuditAnalyticsResponse)
def get_audit_logs_analytics(
    retention_days: int = Query(default=2555, ge=30, le=36500),
    current_user: User = Depends(require_permissions("audit:read")),
    db: Session = Depends(get_db),
) -> AuditAnalyticsResponse:
    return get_audit_analytics(
        db,
        organization_id=current_user.organization_id,
        retention_days=retention_days,
    )


@router.get("/audit-logs/export")
def download_audit_logs_csv(
    request: Request,
    action: str | None = Query(default=None),
    actor_user_id: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    current_user: User = Depends(require_permissions("audit:read")),
    db: Session = Depends(get_db),
) -> Response:
    csv_body, generated_at = export_audit_logs_csv(
        db,
        organization_id=current_user.organization_id,
        exporter_user_id=current_user.id,
        action=action,
        actor_user_id=actor_user_id,
        entity_type=entity_type,
        start_date=start_date,
        end_date=end_date,
        search=q,
        ip_address=request.client.host if request.client else None,
    )
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="supplysync-audit-{current_user.organization_id}.csv"',
            "X-Export-Generated-At": generated_at,
            "X-Organization-Id": current_user.organization_id,
        },
    )


@router.get("/audit-logs/{audit_id}", response_model=AuditLogResponse)
def get_single_audit_log(
    audit_id: str,
    current_user: User = Depends(require_permissions("audit:read")),
    db: Session = Depends(get_db),
) -> AuditLogResponse:
    row = get_audit_log_detail(
        db,
        organization_id=current_user.organization_id,
        audit_id=audit_id,
    )
    return AuditLogResponse.model_validate(row)
