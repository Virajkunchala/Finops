"""FastAPI application entrypoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Engine

from finpilot.config import Settings
from finpilot.database import create_database_engine, database_is_ready
from finpilot.routers import auth, finance, organizations


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    """Build the API application with injectable runtime dependencies."""

    runtime_settings = settings or Settings()
    database_engine = engine or create_database_engine(runtime_settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        database_engine.dispose()

    app = FastAPI(title="FinPilot API", version="0.1.0", lifespan=lifespan)
    app.state.engine = database_engine
    app.state.settings = runtime_settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[runtime_settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-File-Name"],
    )
    app.include_router(auth.router)
    app.include_router(organizations.router)
    app.include_router(finance.router)

    @app.get("/healthz", tags=["health"])
    def health() -> dict[str, str]:
        """Report process liveness without depending on external services."""

        return {"status": "ok"}

    @app.get("/readyz", tags=["health"])
    def readiness(request: Request, response: Response) -> dict[str, str]:
        """Report readiness only when the database accepts a simple query."""

        if not database_is_ready(request.app.state.engine):
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "unavailable"}
        return {"status": "ready"}

    return app


app = create_app()
