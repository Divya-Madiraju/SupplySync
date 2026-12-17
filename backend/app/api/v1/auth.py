"""Authentication and session endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_user_permission_codes
from app.models.auth import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    OrganizationRegisterRequest,
    RefreshRequest,
    TokenPairResponse,
    UserResponse,
)
from app.services.auth_service import (
    authenticate_user,
    ensure_system_permissions,
    logout_session,
    refresh_tokens,
    register_organization_and_admin,
)

router = APIRouter(prefix="/auth")


@router.post("/register", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
def register_organization(
    payload: OrganizationRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Register a new enterprise tenant organization and its initial administrator."""
    ip_addr = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent")
    return register_organization_and_admin(
        db,
        payload,
        ip_address=ip_addr,
        user_agent=user_agent,
    )


@router.post("/login", response_model=TokenPairResponse, status_code=status.HTTP_200_OK)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Authenticate with email and password to receive access and refresh tokens."""
    ip_addr = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent")
    return authenticate_user(db, payload, ip_address=ip_addr, user_agent=user_agent)


@router.post("/refresh", response_model=TokenPairResponse, status_code=status.HTTP_200_OK)
def refresh(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Rotate refresh token and issue a fresh JWT pair."""
    user_agent = request.headers.get("User-Agent")
    return refresh_tokens(db, payload.refresh_token, user_agent=user_agent)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Revoke refresh token(s) for the current user."""
    ip_addr = request.client.host if request.client else None
    logout_session(
        db,
        user=current_user,
        refresh_token=payload.refresh_token,
        ip_address=ip_addr,
    )


@router.get("/me")
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return the authenticated user profile, organization, and resolved permission codes."""
    perms = sorted(get_user_permission_codes(current_user))
    if current_user.is_org_admin:
        perms = sorted(set(perms) | set(ensure_system_permissions(db).keys()))
    return {
        "user": UserResponse.model_validate(current_user),
        "organization": {
            "id": current_user.organization.id,
            "name": current_user.organization.name,
            "slug": current_user.organization.slug,
            "base_currency": current_user.organization.base_currency,
        },
        "permissions": perms,
    }
