# Architecture

## Current system shape

FinPilot is a monorepo with a Next.js and TypeScript web app in `apps/web` and a FastAPI service in `apps/api`. PostgreSQL is the structured data store. Docker Compose runs the web app, API, and database for local development. GitHub Actions runs backend and frontend checks.

The API uses synchronous SQLAlchemy with PostgreSQL via psycopg. `GET /healthz` is a liveness check and does not depend on the database. `GET /readyz` runs a lightweight database query and returns `503` when the database is unavailable. Implemented milestones are M0-M6 and M9: identity and membership, staged CSV/XLSX validation, normalized source-linked records, candidate reconciliation, evidence-backed findings, deterministic dashboard calculations, and a printable deterministic brief. M7 AI analysis, completion of M8 evidence presentation, and M10 pilot hardening remain open. Password recovery requires configured email delivery and is not available yet.

## Boundaries

- Financial truth belongs in validated records and deterministic application logic.
- No financial facts are currently sent to an AI provider. Adding this requires approval of the data sent and retention policy, plus user-visible disclosure. Any future AI layer may explain structured facts but is not a system of record or calculator.
- Raw financial source data is stored unchanged; normalized rows retain source-file and row lineage.
- Authentication, organization membership, and tenant scoping are enforced by the API before any tenant-owned data is returned.
- `packages/types` and `packages/ui` are reserved for shared contracts and UI when there is a concrete use for them.

## Local services

Compose service names are `web`, `api`, and `db`. The API waits for PostgreSQL's health check before starting. The web app provides the M1 registration, login, and workspace flow.

See [DEVELOPMENT.md](DEVELOPMENT.md) for commands and [DECISIONS.md](DECISIONS.md) for recorded architecture choices.
# M1 identity and tenant boundary

The API issues opaque cookie sessions backed by `user_sessions`. User, organization, and membership records live in PostgreSQL. Every organization-scoped endpoint resolves the requested organization through the authenticated user's membership before returning data. Authorization is enforced in API dependencies and route handlers; the browser UI is not an authorization boundary.

The web app's `/login` page supports registration, login, workspace listing/creation, and logout. It keeps the CSRF token in component memory and sends it in a request header for state changes. The workspace page provides finance uploads, summary metrics, reconciliation review, findings, evidence lookup, and a printable period brief.
