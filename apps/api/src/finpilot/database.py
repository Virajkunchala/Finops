"""Database engine construction and readiness check."""

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


def create_database_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine for the configured database."""

    return create_engine(database_url, pool_pre_ping=True)


def database_is_ready(engine: Engine) -> bool:
    """Return whether a simple query can reach the configured database."""

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return False
    return True


def get_db(request: Request) -> Iterator[Session]:
    """Provide a request-scoped SQLAlchemy session."""

    with Session(request.app.state.engine) as session:
        yield session
