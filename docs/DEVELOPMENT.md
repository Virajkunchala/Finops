# Development

## Requirements

- Docker Compose plugin
- Node.js 20.9 or newer and npm, if running the frontend outside Docker
- Python 3.11 or newer, if running the API outside Docker

## Start the full local stack

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The web app is available at `http://localhost:3000`, the API at `http://localhost:8000`, and PostgreSQL at `localhost:5432`. API liveness is `http://localhost:8000/healthz`; readiness (including a database check) is `http://localhost:8000/readyz`.

The Compose credentials are for local development only. Do not reuse them in shared or deployed environments. Container build and run validation can be deferred using [FINAL-DOCKER-VALIDATION.md](FINAL-DOCKER-VALIDATION.md).

## Run the API locally

```powershell
Set-Location apps/api
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
$env:DATABASE_URL = "postgresql+psycopg://finpilot:local-dev-password-change-me@localhost:5432/finpilot"
python -m alembic upgrade head
$env:COOKIE_SECURE = "false"
$env:SESSION_COOKIE_NAME = "finpilot_session"
python -m uvicorn finpilot.main:app --reload --app-dir src
```

### Run without Docker or PostgreSQL

For a local smoke run, SQLite can be used instead of PostgreSQL. From `apps/api`, in the same PowerShell window used to start Uvicorn:

```powershell
$env:DATABASE_URL = "sqlite+pysqlite:///./finpilot-dev.db"
$env:COOKIE_SECURE = "false"
$env:SESSION_COOKIE_NAME = "finpilot_session"
python -m alembic upgrade head
python -m uvicorn finpilot.main:app --reload --app-dir src
```

This creates `apps/api/finpilot-dev.db` and applies all migrations through the current schema. Keep this file local; PostgreSQL remains the supported database for the Compose stack and deployed environments.

Run backend checks from the repository root:

```powershell
Set-Location apps/api
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy src/finpilot
Set-Location ../..
```

## Run the frontend locally

```powershell
Set-Location apps/web
npm ci
npm run dev
```

Run frontend checks in `apps/web`:

```powershell
npm run lint
npm run typecheck
npm run build
```

## Database migrations

Migrations `0001_identity_and_workspaces`, `0002_workspace_finance`, and `0003_xlsx_imports` create the identity, workspace, and CSV/XLSX finance schema. Apply them from `apps/api` with `python -m alembic upgrade head`. For future schema changes, create a migration with `python -m alembic revision --autogenerate -m "describe change"`, review it, then apply it with `python -m alembic upgrade head`. Never edit a deployed schema manually.

## Scope

Implemented: M0 foundation, M1 identity/workspaces, M2 CSV/XLSX import and source evidence, M3 deterministic summaries/comparison indicators, M4 dashboard, M5 review-only exact reconciliation, M6 findings, and M9 deterministic printable finance brief. Still open: M7 AI analyst (pending approval for external processing of sensitive financial facts), remaining M8 evidence/audit presentation, and M10 pilot hardening. Partial-payment reconciliation, PDF ingestion, password recovery, invitation delivery, and audit history are also not implemented. The evidence dialog now shows up to ten supporting source rows for a finding. Start the web app with `npm run dev` in `apps/web` and use `http://localhost:3000/login`. Select a workspace to open its finance page. Set the API's `FRONTEND_ORIGIN` to the exact web origin.
