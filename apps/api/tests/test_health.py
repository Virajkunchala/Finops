"""Tests for M0 liveness, readiness, and app startup."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool

from finpilot.config import Settings
from finpilot.main import create_app


@pytest.fixture
def engine() -> Iterator[Engine]:
    """Provide a fast isolated in-memory database for readiness checks."""

    test_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    yield test_engine
    test_engine.dispose()


def test_app_starts_and_health_endpoint_reports_liveness(engine: Engine) -> None:
    app = create_app(Settings(database_url="sqlite+pysqlite:///:memory:"), engine=engine)

    with TestClient(app) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_succeeds_when_database_is_reachable(engine: Engine) -> None:
    app = create_app(Settings(database_url="sqlite+pysqlite:///:memory:"), engine=engine)

    with TestClient(app) as client:
        response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_readiness_fails_safely_when_database_is_unavailable(engine: Engine) -> None:
    app = create_app(Settings(database_url="sqlite+pysqlite:///:memory:"), engine=engine)

    def fail_connection(*args: object, **kwargs: object) -> None:
        raise OperationalError("connect", {}, RuntimeError("private connection detail"))

    engine.connect = fail_connection  # type: ignore[method-assign]
    with TestClient(app) as client:
        response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert "private connection detail" not in response.text
