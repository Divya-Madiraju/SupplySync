"""Authentication, organization lifecycle, RBAC, and audit logging services."""

from __future__ import annotations

from datetime import timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import utc_now
from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_user_permission_codes,
    hash_password,
    verify_password,
)
from app.models.auth import AuditLog, Organization, Permission, RefreshSession, Role, User
from app.schemas.auth import (
    LoginRequest,
    OrganizationRegisterRequest,
    OrganizationUpdateRequest,
    RoleCreateRequest,
    TokenPairResponse,
    UserCreateRequest,
    UserUpdateRequest,
)

DEFAULT_PERMISSIONS: list[tuple[str, str, str]] = [
    ("org:read", "admin", "View organization settings"),
    ("org:write", "admin", "Update organization settings"),
    ("users:read", "admin", "List organization users and roles"),
    ("users:write", "admin", "Create and manage organization users and roles"),
    ("audit:read", "admin", "View security and operational audit logs"),
    ("products:read", "products", "View product catalog and categories"),
    ("products:write", "products", "Create and update products and categories"),
    ("suppliers:read", "suppliers", "View suppliers, contracts, and performance"),
    ("suppliers:write", "suppliers", "Manage suppliers, onboarding, and contracts"),
    ("procurement:read", "procurement", "View requisitions, RFQs, and purchase orders"),
    ("procurement:write", "procurement", "Create and manage procurement workflows"),
    ("procurement:approve", "procurement", "Approve purchase requisitions and purchase orders"),
    ("inventory:read", "inventory", "View stock levels, movements, and alerts"),
    ("inventory:write", "inventory", "Adjust, transfer, and reconcile inventory"),
    ("warehouses:read", "warehouses", "View warehouses, bins, and capacity"),
    ("warehouses:write", "warehouses", "Manage warehouses, bins, and fulfillment tasks"),
    ("shipments:read", "shipments", "View shipments, milestones, and tracking"),
    ("shipments:write", "shipments", "Manage shipments, exceptions, and deliveries"),
    ("fleet:read", "fleet", "View vehicles, drivers, and routes"),
    ("fleet:write", "fleet", "Manage fleet, drivers, and route plans"),
    ("drivers:pii_read", "fleet", "View unmasked driver license and personal contact PII"),
    ("freight:read", "freight", "View freight rates, expenses, and freight invoices"),
    ("freight:write", "freight", "Manage freight rates, expenses, and invoice audits"),
    ("analytics:read", "analytics", "View BI dashboards, forecasts, and risk intelligence"),
    ("analytics:write", "analytics", "Save BI dashboards, run forecasts, and manage anomaly cases"),
    ("contracts:read", "contracts", "View supplier contracts, SLAs, and renewal schedules"),
    ("contracts:write", "contracts", "Create and manage contract versions, documents, and SLAs"),
    ("contracts:approve", "contracts", "Approve or reject supplier contracts and renewals"),
    ("quality:read", "quality", "View quality inspections, defects, and CAPA records"),
    ("quality:write", "quality", "Record inspections, defects, quality scores, and CAPA actions"),
    ("compliance:read", "compliance", "View compliance rules, certifications, and supplier audits"),
    ("compliance:write", "compliance", "Manage compliance profiles, violations, and audits"),
    ("returns:read", "returns", "View reverse logistics RMAs, repairs, and disposals"),
    ("returns:write", "returns", "Process return authorizations, inspections, repairs, and disposals"),
    ("trade:read", "trade", "View import/export shipments, customs declarations, and trade docs"),
    ("trade:write", "trade", "Manage import/export records, declarations, and trade compliance"),
    ("finance:read", "finance", "View supply chain payables, reconciliations, and budget utilization"),
    ("finance:write", "finance", "Manage vendor payments, schedules, and invoice reconciliations"),
    ("finance:approve", "finance", "Approve vendor payments and financial settlements"),
    ("traceability:read", "traceability", "View batch lineage and product recall records"),
    ("traceability:write", "traceability", "Manage batch provenance events and product recalls"),
    ("coldchain:read", "coldchain", "View cold chain profiles, temperature telemetry, and excursion alerts"),
    ("coldchain:write", "coldchain", "Configure cold chain ranges and record temperature readings"),
    ("network:read", "network", "View distribution centers, zones, and network capacity"),
    ("network:write", "network", "Configure distribution network zones and inter-DC transfers"),
    ("notifications:read", "notifications", "View in-app notifications, preferences, and delivery history"),
    ("notifications:write", "notifications", "Manage notification preferences, webhooks, and email retries"),
    ("automation:read", "automation", "View alert rules, background jobs, workflows, and scheduled reports"),
    ("automation:write", "automation", "Configure alert rules, trigger background jobs, and manage schedules"),
    ("workflows:approve", "automation", "Execute approval workflow transitions for purchase orders and contracts"),
    ("orders:read", "orders", "View customer orders, allocation status, and analytics"),
    ("orders:write", "orders", "Create, confirm, allocate, and cancel customer orders"),
    ("orders:fulfill", "orders", "Fulfill customer orders and dispatch outbound shipments"),
]

DEFAULT_ROLE_TEMPLATES: dict[str, tuple[str, list[str]]] = {
    "Org Admin": ("Full administrative access across all modules", [p[0] for p in DEFAULT_PERMISSIONS]),
    "Supply Chain Manager": (
        "End-to-end operational control and approvals",
        [
            "org:read",
            "users:read",
            "products:read",
            "products:write",
            "suppliers:read",
            "suppliers:write",
            "procurement:read",
            "procurement:write",
            "procurement:approve",
            "inventory:read",
            "inventory:write",
            "warehouses:read",
            "warehouses:write",
            "shipments:read",
            "shipments:write",
            "fleet:read",
            "fleet:write",
            "drivers:pii_read",
            "freight:read",
            "freight:write",
            "analytics:read",
            "analytics:write",
            "contracts:read",
            "contracts:write",
            "contracts:approve",
            "quality:read",
            "quality:write",
            "compliance:read",
            "compliance:write",
            "returns:read",
            "returns:write",
            "trade:read",
            "trade:write",
            "finance:read",
            "finance:write",
            "finance:approve",
            "traceability:read",
            "traceability:write",
            "coldchain:read",
            "coldchain:write",
            "network:read",
            "network:write",
            "notifications:read",
            "notifications:write",
            "automation:read",
            "automation:write",
            "workflows:approve",
            "orders:read",
            "orders:write",
            "orders:fulfill",
        ],
    ),
    "Procurement Specialist": (
        "Supplier management, RFQs, and purchase orders",
        [
            "products:read",
            "suppliers:read",
            "suppliers:write",
            "procurement:read",
            "procurement:write",
            "inventory:read",
            "analytics:read",
            "contracts:read",
            "contracts:write",
            "finance:read",
            "notifications:read",
            "automation:read",
        ],
    ),
    "Warehouse Operator": (
        "Warehouse bins, receiving, picking, packing, and stock movements",
        [
            "products:read",
            "inventory:read",
            "inventory:write",
            "warehouses:read",
            "warehouses:write",
            "shipments:read",
            "quality:read",
            "returns:read",
            "notifications:read",
            "coldchain:read",
            "orders:read",
            "orders:fulfill",
        ],
    ),
    "Logistics Coordinator": (
        "Shipments, fleet dispatch, routes, and deliveries",
        [
            "warehouses:read",
            "shipments:read",
            "shipments:write",
            "fleet:read",
            "fleet:write",
            "drivers:pii_read",
            "freight:read",
            "freight:write",
            "analytics:read",
            "trade:read",
            "returns:read",
            "coldchain:read",
            "network:read",
            "orders:read",
            "orders:fulfill",
        ],
    ),
    "Read-Only Analyst": (
        "Cross-module operational visibility and BI analytics",
        [
            "products:read",
            "suppliers:read",
            "procurement:read",
            "inventory:read",
            "warehouses:read",
            "shipments:read",
            "fleet:read",
            "analytics:read",
            "contracts:read",
            "quality:read",
            "compliance:read",
            "returns:read",
            "trade:read",
            "finance:read",
            "traceability:read",
            "coldchain:read",
            "network:read",
            "orders:read",
        ],
    ),
}


def ensure_system_permissions(db: Session) -> dict[str, Permission]:
    """Ensure all canonical system permissions exist in the database."""
    existing = {p.code: p for p in db.execute(select(Permission)).scalars().all()}
    created = False
    for code, module, description in DEFAULT_PERMISSIONS:
        if code not in existing:
            perm = Permission(code=code, module=module, description=description)
            db.add(perm)
            existing[code] = perm
            created = True
    if created:
        db.flush()
    return existing


def seed_organization_roles(db: Session, organization_id: str) -> dict[str, Role]:
    """Seed standard RBAC roles for a newly created organization."""
    perms_by_code = ensure_system_permissions(db)
    roles: dict[str, Role] = {}
    for role_name, (description, codes) in DEFAULT_ROLE_TEMPLATES.items():
        role = Role(
            organization_id=organization_id,
            name=role_name,
            description=description,
            is_system=True,
            permissions=[perms_by_code[c] for c in codes if c in perms_by_code],
        )
        db.add(role)
        roles[role_name] = role
    db.flush()
    return roles


def record_audit_event(
    db: Session,
    *,
    organization_id: str,
    actor_user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    notes: str | None = None,
) -> AuditLog:
    """Append an immutable audit log entry inside the active transaction."""
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=ip_address,
        notes=notes,
    )
    db.add(entry)
    return entry


def _issue_token_pair(
    db: Session,
    *,
    user: User,
    user_agent: str | None = None,
) -> TokenPairResponse:
    perm_codes = sorted(get_user_permission_codes(user))
    if user.is_org_admin:
        # Org admins hold all system permissions implicitly
        all_perms = ensure_system_permissions(db)
        perm_codes = sorted(set(perm_codes) | set(all_perms.keys()))

    role_names = [r.name for r in user.roles]
    access_token, expires_in = create_access_token(
        user_id=user.id,
        organization_id=user.organization_id,
        roles=role_names,
        permissions=perm_codes,
        is_org_admin=user.is_org_admin,
    )
    refresh_token, jti, expires_at = create_refresh_token(
        user_id=user.id,
        organization_id=user.organization_id,
    )
    session = RefreshSession(
        user_id=user.id,
        organization_id=user.organization_id,
        jti=jti,
        expires_at=expires_at,
        user_agent=user_agent,
    )
    db.add(session)
    db.flush()

    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=user,
        organization=user.organization,
        permissions=perm_codes,
    )


def register_organization_and_admin(
    db: Session,
    payload: OrganizationRegisterRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> TokenPairResponse:
    """Create a new tenant organization, seed RBAC roles, and create the initial Org Admin."""
    slug_exists = db.execute(
        select(Organization.id).where(Organization.slug == payload.organization_slug.lower())
    ).scalar_one_or_none()
    if slug_exists:
        raise ConflictError(
            "Organization slug is already registered",
            details={"organization_slug": payload.organization_slug},
        )

    org = Organization(
        name=payload.organization_name.strip(),
        slug=payload.organization_slug.lower().strip(),
        industry=payload.industry,
        country=payload.country,
        base_currency=payload.base_currency.upper(),
        timezone=payload.timezone,
    )
    db.add(org)
    db.flush()

    roles = seed_organization_roles(db, org.id)
    admin_role = roles["Org Admin"]

    user = User(
        organization_id=org.id,
        email=payload.admin_email.lower().strip(),
        full_name=payload.admin_full_name.strip(),
        password_hash=hash_password(payload.admin_password),
        job_title="Organization Administrator",
        is_active=True,
        is_org_admin=True,
        last_login_at=utc_now(),
        roles=[admin_role],
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        organization_id=org.id,
        actor_user_id=user.id,
        action="organization.registered",
        entity_type="organization",
        entity_id=org.id,
        details={"slug": org.slug, "admin_email": user.email},
        ip_address=ip_address,
    )

    token_pair = _issue_token_pair(db, user=user, user_agent=user_agent)
    db.commit()
    return token_pair


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> TokenPairResponse:
    """Authenticate an existing user by email (+ optional org slug) and password."""
    stmt = (
        select(User)
        .join(Organization, User.organization_id == Organization.id)
        .where(User.email == payload.email.lower().strip())
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .options(selectinload(User.organization))
    )
    if payload.organization_slug:
        stmt = stmt.where(Organization.slug == payload.organization_slug.lower().strip())

    matches = db.execute(stmt).scalars().all()
    if not matches:
        raise AuthenticationError("Invalid email or password")
    if len(matches) > 1 and not payload.organization_slug:
        raise AuthenticationError(
            "Multiple organizations match this email; please specify organization_slug"
        )

    user = matches[0]
    if not verify_password(payload.password, user.password_hash):
        raise AuthenticationError("Invalid email or password")
    if not user.is_active or not user.organization.is_active:
        raise AuthenticationError("Account or organization is inactive")

    user.last_login_at = utc_now()
    record_audit_event(
        db,
        organization_id=user.organization_id,
        actor_user_id=user.id,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
        ip_address=ip_address,
    )
    token_pair = _issue_token_pair(db, user=user, user_agent=user_agent)
    db.commit()
    return token_pair


def refresh_tokens(
    db: Session,
    refresh_token: str,
    *,
    user_agent: str | None = None,
) -> TokenPairResponse:
    """Validate and rotate a refresh token session."""
    payload = decode_token(refresh_token, expected_type="refresh")
    jti = payload.get("jti")
    user_id = payload.get("sub")
    org_id = payload.get("org_id")

    session = db.execute(
        select(RefreshSession).where(RefreshSession.jti == jti, RefreshSession.user_id == user_id)
    ).scalar_one_or_none()
    if session is None or session.revoked_at is not None:
        raise AuthenticationError("Refresh session is revoked or invalid")

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= utc_now():
        raise AuthenticationError("Refresh session has expired")

    user = db.execute(
        select(User)
        .where(User.id == user_id, User.organization_id == org_id)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .options(selectinload(User.organization))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise AuthenticationError("User not found or inactive")

    session.revoked_at = utc_now()
    token_pair = _issue_token_pair(db, user=user, user_agent=user_agent)
    db.commit()
    return token_pair


def logout_session(
    db: Session,
    *,
    user: User,
    refresh_token: str | None = None,
    ip_address: str | None = None,
) -> None:
    """Revoke the provided refresh token (or all active sessions for the user)."""
    now = utc_now()
    if refresh_token:
        payload = decode_token(refresh_token, expected_type="refresh")
        jti = payload.get("jti")
        session = db.execute(
            select(RefreshSession).where(RefreshSession.jti == jti, RefreshSession.user_id == user.id)
        ).scalar_one_or_none()
        if session and session.revoked_at is None:
            session.revoked_at = now
    else:
        sessions = db.execute(
            select(RefreshSession).where(
                RefreshSession.user_id == user.id,
                RefreshSession.revoked_at.is_(None),
            )
        ).scalars().all()
        for session in sessions:
            session.revoked_at = now

    record_audit_event(
        db,
        organization_id=user.organization_id,
        actor_user_id=user.id,
        action="auth.logout",
        entity_type="user",
        entity_id=user.id,
        ip_address=ip_address,
    )
    db.commit()


def create_organization_user(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: UserCreateRequest,
) -> User:
    """Create a user inside the actor's organization and assign scoped roles."""
    email_norm = payload.email.lower().strip()
    existing = db.execute(
        select(User.id).where(User.organization_id == organization_id, User.email == email_norm)
    ).scalar_one_or_none()
    if existing:
        raise ConflictError("A user with this email already exists in this organization")

    roles: list[Role] = []
    if payload.role_ids:
        roles = list(
            db.execute(
                select(Role).where(Role.organization_id == organization_id, Role.id.in_(payload.role_ids))
            )
            .scalars()
            .all()
        )
        if len(roles) != len(set(payload.role_ids)):
            raise ValidationDomainError("One or more role_ids do not belong to this organization")

    user = User(
        organization_id=organization_id,
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        job_title=payload.job_title,
        is_active=True,
        is_org_admin=payload.is_org_admin,
        roles=roles,
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="user.created",
        entity_type="user",
        entity_id=user.id,
        details={"email": user.email, "roles": [r.name for r in roles]},
    )
    db.commit()
    db.refresh(user)
    return user


def update_organization_user(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    user_id: str,
    payload: UserUpdateRequest,
) -> User:
    """Update user profile, status, or roles within the tenant organization."""
    user = db.execute(
        select(User)
        .where(User.id == user_id, User.organization_id == organization_id)
        .options(selectinload(User.roles))
    ).scalar_one_or_none()
    if user is None:
        raise NotFoundError("User not found in organization")

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.job_title is not None:
        user.job_title = payload.job_title
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.is_org_admin is not None:
        user.is_org_admin = payload.is_org_admin
    if payload.role_ids is not None:
        roles = list(
            db.execute(
                select(Role).where(Role.organization_id == organization_id, Role.id.in_(payload.role_ids))
            )
            .scalars()
            .all()
        )
        if len(roles) != len(set(payload.role_ids)):
            raise ValidationDomainError("One or more role_ids do not belong to this organization")
        user.roles = roles

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="user.updated",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return user


def create_custom_role(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: RoleCreateRequest,
) -> Role:
    """Create a custom organization role with specific permission codes."""
    existing = db.execute(
        select(Role.id).where(Role.organization_id == organization_id, Role.name == payload.name.strip())
    ).scalar_one_or_none()
    if existing:
        raise ConflictError("Role name already exists in this organization")

    perms_by_code = ensure_system_permissions(db)
    unknown = [c for c in payload.permission_codes if c not in perms_by_code]
    if unknown:
        raise ValidationDomainError("Unknown permission codes requested", details={"unknown": unknown})

    role = Role(
        organization_id=organization_id,
        name=payload.name.strip(),
        description=payload.description,
        is_system=False,
        permissions=[perms_by_code[c] for c in set(payload.permission_codes)],
    )
    db.add(role)
    db.flush()

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="role.created",
        entity_type="role",
        entity_id=role.id,
        details={"name": role.name, "permissions": sorted(set(payload.permission_codes))},
    )
    db.commit()
    db.refresh(role)
    return role


def update_current_organization(
    db: Session,
    *,
    organization: Organization,
    actor: User,
    payload: OrganizationUpdateRequest,
) -> Organization:
    """Update tenant organization profile."""
    if payload.name is not None:
        organization.name = payload.name.strip()
    if payload.industry is not None:
        organization.industry = payload.industry
    if payload.country is not None:
        organization.country = payload.country
    if payload.base_currency is not None:
        organization.base_currency = payload.base_currency.upper()
    if payload.timezone is not None:
        organization.timezone = payload.timezone

    record_audit_event(
        db,
        organization_id=organization.id,
        actor_user_id=actor.id,
        action="organization.updated",
        entity_type="organization",
        entity_id=organization.id,
    )
    db.commit()
    db.refresh(organization)
    return organization


def list_audit_logs(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    action: str | None = None,
) -> tuple[list[AuditLog], PaginationMeta]:
    """List tenant-scoped audit logs in reverse chronological order."""
    stmt = select(AuditLog).where(AuditLog.organization_id == organization_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    stmt = stmt.order_by(AuditLog.created_at.desc())
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta
