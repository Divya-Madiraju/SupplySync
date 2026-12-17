"""Security utilities: Argon2 password hashing, JWT tokens, and RBAC dependencies."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AuthenticationError, AuthorizationError

_ph = PasswordHasher()
_bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _ph.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def create_access_token(
    *,
    user_id: str,
    organization_id: str,
    roles: list[str],
    permissions: list[str],
    is_org_admin: bool,
) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    exp = now + expires_delta
    payload = {
        "sub": user_id,
        "org_id": organization_id,
        "roles": roles,
        "permissions": permissions,
        "is_org_admin": is_org_admin,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(expires_delta.total_seconds())


def create_refresh_token(*, user_id: str, organization_id: str) -> tuple[str, str, datetime]:
    """Create a signed JWT refresh token and return (token, jti, expires_at)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    jti = str(uuid.uuid4())
    payload = {
        "sub": user_id,
        "org_id": organization_id,
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at


def decode_token(token: str, expected_type: str = "access") -> dict:
    """Decode and validate a JWT token's signature, expiry, and token type."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise AuthenticationError("Invalid or expired authentication token") from exc

    if payload.get("type") != expected_type or not payload.get("sub"):
        raise AuthenticationError("Invalid token type")
    return payload


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(_bearer_scheme),
    db: Session = Depends(get_db),
):
    """FastAPI dependency resolving the authenticated active User."""
    from app.models.auth import Role, User

    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Missing bearer authentication token")

    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = payload["sub"]
    org_id = payload.get("org_id")

    stmt = (
        select(User)
        .where(User.id == user_id, User.organization_id == org_id)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .options(selectinload(User.organization))
    )
    user = db.execute(stmt).scalar_one_or_none()
    if user is None or not user.is_active:
        raise AuthenticationError("User account is inactive or not found")
    if user.organization is None or not user.organization.is_active:
        raise AuthenticationError("Organization is inactive")
    return user


def get_user_permission_codes(user) -> set[str]:
    """Return the union of all permission codes assigned to the user's roles."""
    perms: set[str] = set()
    for role in user.roles:
        for perm in role.permissions:
            perms.add(perm.code)
    return perms


def require_permissions(*required_codes: str) -> Callable:
    """Dependency factory enforcing that the authenticated user holds required permissions."""

    def _checker(current_user=Depends(get_current_user)):
        if current_user.is_org_admin:
            return current_user
        user_perms = get_user_permission_codes(current_user)
        missing = [code for code in required_codes if code not in user_perms]
        if missing:
            raise AuthorizationError(
                "Insufficient permissions for this operation",
                details={"missing_permissions": missing},
            )
        return current_user

    return _checker
