"""Application services for registration and server-side sessions."""

from datetime import UTC, datetime, timedelta
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from finpilot.config import Settings
from finpilot.models import Membership, Organization, User, UserSession
from finpilot.security import hash_secret, new_secret


class SessionTokens(NamedTuple):
    session: UserSession
    session_token: str
    csrf_token: str


def issue_session(db: Session, user: User, settings: Settings) -> SessionTokens:
    """Create a server-side session and return its one-time raw credentials."""

    session_token = new_secret()
    csrf_token = new_secret()
    session = UserSession(
        user_id=user.id,
        token_hash=hash_secret(session_token),
        csrf_token_hash=hash_secret(csrf_token),
        expires_at=datetime.now(UTC) + timedelta(seconds=settings.session_ttl_seconds),
    )
    db.add(session)
    return SessionTokens(session, session_token, csrf_token)


def membership_response_rows(db: Session, user_id: UUID) -> list[tuple[Organization, Membership]]:
    """Fetch only organizations to which the given user belongs."""

    return list(
        db.execute(
            select(Organization, Membership)
            .join(Membership, Membership.organization_id == Organization.id)
            .where(Membership.user_id == user_id)
            .order_by(Organization.name)
        ).all()
    )
