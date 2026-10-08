"""Registration, login, current-user, and logout endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finpilot.database import get_db
from finpilot.dependencies import (
    AuthContext,
    get_auth_context,
    require_csrf,
    require_expected_origin,
)
from finpilot.models import Membership, Organization, User
from finpilot.schemas import (
    AuthResponse,
    LoginRequest,
    MembershipResponse,
    MembershipRole,
    OrganizationResponse,
    RegisterRequest,
    UserResponse,
)
from finpilot.security import hash_password, hash_secret, new_secret, verify_password
from finpilot.services.auth import issue_session, membership_response_rows

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
_DUMMY_PASSWORD_HASH = hash_password(new_secret())


def _auth_response(db: Session, user: User, csrf_token: str) -> AuthResponse:
    memberships = [
        MembershipResponse(
            organization=OrganizationResponse.model_validate(organization),
            role=MembershipRole(membership.role),
        )
        for organization, membership in membership_response_rows(db, user.id)
    ]
    return AuthResponse(
        user=UserResponse(id=user.id, email=user.email),
        memberships=memberships,
        csrf_token=csrf_token,
    )


def _set_session_cookie(response: Response, request: Request, token: str) -> None:
    settings = request.app.state.settings
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Create a user and their initial owner workspace."""

    require_expected_origin(request)
    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Account already exists")

    try:
        user = User(email=payload.email, password_hash=hash_password(payload.password))
        organization = Organization(name=payload.organization_name)
        db.add_all([user, organization])
        db.flush()
        db.add(Membership(organization_id=organization.id, user_id=user.id, role="owner"))
        tokens = issue_session(db, user, request.app.state.settings)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Account already exists"
        ) from exc

    _set_session_cookie(response, request, tokens.session_token)
    return _auth_response(db, user, tokens.csrf_token)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Authenticate credentials and create a fresh server-side session."""

    require_expected_origin(request)
    user = db.scalar(select(User).where(User.email == payload.email))
    stored_hash = user.password_hash if user is not None else _DUMMY_PASSWORD_HASH
    password_valid = verify_password(payload.password, stored_hash)
    if user is None or not user.is_active or not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    tokens = issue_session(db, user, request.app.state.settings)
    db.commit()
    _set_session_cookie(response, request, tokens.session_token)
    return _auth_response(db, user, tokens.csrf_token)


@router.get("/me", response_model=AuthResponse)
def current_user(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Return the caller and rotate its synchronizer CSRF token."""

    csrf_token = new_secret()
    auth.session.csrf_token_hash = hash_secret(csrf_token)
    db.commit()
    return _auth_response(db, auth.user, csrf_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    """Revoke the current session and expire its browser cookie."""

    auth.session.revoked_at = datetime.now(UTC)
    db.commit()
    response.delete_cookie(
        key=request.app.state.settings.session_cookie_name,
        path="/",
        secure=request.app.state.settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
