"""Identity, session, role, and tenant isolation behavior."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from finpilot.config import Settings
from finpilot.main import create_app
from finpilot.models import Base

ORIGIN = "http://localhost:3000"


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        Settings(database_url="sqlite+pysqlite:///:memory:", cookie_secure=False), engine=engine
    )
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


def register(client: TestClient, email: str, organization: str) -> dict[str, object]:
    response = client.post(
        "/api/v1/auth/register",
        headers={"Origin": ORIGIN},
        json={
            "email": email,
            "password": "correct-horse-battery",
            "organization_name": organization,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_registration_session_workspace_and_csrf(client: TestClient) -> None:
    result = register(client, "owner@example.com", "Owner workspace")
    assert result["user"]["email"] == "owner@example.com"
    assert result["memberships"][0]["role"] == "owner"
    session_cookie = next(
        cookie for cookie in client.cookies.jar if cookie.name == "__Host-finpilot_session"
    )
    assert "HttpOnly" in session_cookie._rest

    workspace_id = result["memberships"][0]["organization"]["id"]
    assert client.get(f"/api/v1/organizations/{workspace_id}").status_code == 200
    assert client.post("/api/v1/organizations", json={"name": "Blocked"}).status_code == 403

    csrf = result["csrf_token"]
    created = client.post(
        "/api/v1/organizations",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Second workspace"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "owner"


def test_duplicate_account_bad_login_and_logout_revoke_session(client: TestClient) -> None:
    register(client, "person@example.com", "Workspace")
    duplicate = client.post(
        "/api/v1/auth/register",
        headers={"Origin": ORIGIN},
        json={
            "email": "PERSON@example.com",
            "password": "correct-horse-battery",
            "organization_name": "Other",
        },
    )
    assert duplicate.status_code == 409

    client.cookies.clear()
    bad_login = client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": "person@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401
    login = client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": "person@example.com", "password": "correct-horse-battery"},
    )
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_membership_controls_workspace_visibility(client: TestClient) -> None:
    owner = register(client, "owner@example.com", "Private workspace")
    organization_id = owner["memberships"][0]["organization"]["id"]
    client.cookies.clear()
    outsider = register(client, "outsider@example.com", "Other workspace")
    assert outsider["memberships"][0]["organization"]["id"] != organization_id
    assert client.get(f"/api/v1/organizations/{organization_id}").status_code == 404
    assert client.get(f"/api/v1/organizations/{organization_id}/members").status_code == 404


def test_rejects_untrusted_auth_origin(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        headers={"Origin": "https://attacker.example"},
        json={
            "email": "person@example.com",
            "password": "correct-horse-battery",
            "organization_name": "Workspace",
        },
    )
    assert response.status_code == 403


def test_owner_role_assignment_and_admin_restrictions(client: TestClient) -> None:
    owner = register(client, "owner@example.com", "Team workspace")
    organization_id = owner["memberships"][0]["organization"]["id"]
    client.cookies.clear()
    register(client, "member@example.com", "Member workspace")
    client.cookies.clear()
    owner_login = client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": "owner@example.com", "password": "correct-horse-battery"},
    )
    csrf = owner_login.json()["csrf_token"]
    member = client.post(
        f"/api/v1/organizations/{organization_id}/members",
        headers={"X-CSRF-Token": csrf},
        json={"email": "member@example.com", "role": "admin"},
    )
    assert member.status_code == 201, member.text
    member_id = member.json()["user_id"]

    client.cookies.clear()
    client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": "member@example.com", "password": "correct-horse-battery"},
    )
    member_auth = client.get("/api/v1/auth/me").json()
    member_csrf = member_auth["csrf_token"]
    forbidden = client.patch(
        f"/api/v1/organizations/{organization_id}/members/{member_id}",
        headers={"X-CSRF-Token": member_csrf},
        json={"role": "admin"},
    )
    assert forbidden.status_code == 403
