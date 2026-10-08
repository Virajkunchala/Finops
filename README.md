# FinPilot AI

AI finance operations for Indian SMEs. FinPilot works on top of existing financial data; it is not an accounting-system replacement.

The MVP currently includes M0-M6 foundations: account and workspace access, staged CSV/XLSX imports, traceable records, date-filtered financial summaries, previous-period comparisons, indicative unmatched receivable/payable measures, review-only reconciliation suggestions, findings, and source evidence. M9 includes a deterministic printable finance brief. AI Ask Finance (M7), broader evidence presentation (M8), and production hardening (M10) remain open. External AI processing is held until its sensitive-data disclosure and provider retention are approved.

## Repository map

- `apps/web` - Next.js, TypeScript, and Tailwind frontend
- `apps/api` - FastAPI service, SQLAlchemy setup, and Alembic migrations
- `packages/types`, `packages/ui` - reserved for shared contracts and UI
- `skills` - domain and implementation guidance
- `docs` - product, architecture, API, database, security, and development docs
- `infrastructure` - deployment and operations configuration
- `tests` - unit, integration, and end-to-end test areas

## Quick start

Requirements and detailed commands are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Docker setup and final validation steps are in [docs/FINAL-DOCKER-VALIDATION.md](docs/FINAL-DOCKER-VALIDATION.md).

Open the web app at `http://localhost:3000/login` to create an account or sign in. The API exposes `http://localhost:8000/healthz` for liveness and `http://localhost:8000/readyz` for database readiness.

The credentials in `.env.example` are local development defaults only. Replace them with managed secrets before using any shared environment. Never commit `.env`.

## Checks

Backend tests, lint, formatting, and type checking plus frontend lint, type checking, and production build run in GitHub Actions. Local check commands are documented in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Current limitations

FinPilot is not an accounting ledger. Sales less expenses is indicative only; bank movement is not a cash balance; unmatched invoice and bill totals do not account for partial or unimported payments. Matching suggestions require human confirmation. PDF ingestion, password recovery, invitations, audit history, AI analysis, advanced evidence presentation, and production security controls remain incomplete.
