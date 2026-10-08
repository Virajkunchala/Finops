"""Authentication, CSRF, and organization authorization dependencies."""

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from finpilot.database import get_db
from finpilot.models import Membership, Organization, User, UserSession
from finpilot.security import hash_secret


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


def get_auth_context(request: Request, db: Session = Depends(get_db)) -> AuthContext:
    """Resolve the caller from a server-side session cookie."""

    settings = request.app.state.settings
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )

    session_record = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_secret(raw_token))
    )
    if session_record is None or session_record.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )

    expires_at = session_record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )

    user = db.get(User, session_record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )
    return AuthContext(user=user, session=session_record)


def require_csrf(request: Request, auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
    """Require a synchronizer token for cookie-authenticated mutations."""

    csrf_token = request.headers.get("x-csrf-token")
    if not csrf_token or not secrets.compare_digest(
        hash_secret(csrf_token), auth.session.csrf_token_hash
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")
    return auth


def require_expected_origin(request: Request) -> None:
    """Reject browser authentication requests from untrusted origins."""

    origin = request.headers.get("origin")
    expected_origin = request.app.state.settings.frontend_origin.rstrip("/")
    if origin is not None and origin.rstrip("/") != expected_origin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Origin not allowed")


def get_organization_membership(
    organization_id: UUID,
    auth: AuthContext,
    db: Session,
) -> tuple[Organization, Membership]:
    """Resolve a requested workspace only through the caller's membership."""

    row = db.execute(
        select(Organization, Membership)
        .join(Membership, Membership.organization_id == Organization.id)
        .where(Organization.id == organization_id, Membership.user_id == auth.user.id)
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return row


def require_member_manager(role: str, target_role: str | None = None) -> None:
    """Enforce role hierarchy for membership administration."""

    if role == "owner":
        if target_role == "owner":
            raise HTTPException(status_code=400, detail="Owner role changes are not supported")
        return
    if role == "admin" and target_role in (None, "finance_user", "viewer"):
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")


def require_finance_editor(role: str) -> None:
    """Permit financial data changes to owners, admins, and finance users."""

    if role not in ("owner", "admin", "finance_user"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
