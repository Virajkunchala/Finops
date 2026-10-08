# Database

## M1 identity and M2–M3 finance schema

PostgreSQL is the structured application database. Local development uses the `db` service from Docker Compose (PostgreSQL 16); its port is bound to loopback only. Set `DATABASE_URL` for direct API runs. Compose derives the API connection URL from the local PostgreSQL environment values.

The API creates a SQLAlchemy engine with connection pre-ping. `/readyz` runs `SELECT 1`. Migration `0001_identity_and_workspaces` creates users, organizations, memberships, and server-side sessions. Migration `0002_workspace_finance` adds workspace business profile fields, immutable source-file bytes and hashes, staged validation rows, normalized financial records, reconciliation suggestions, and findings. Migration `0003_xlsx_imports` tracks the source format and worksheet used for XLSX provenance. Every normalized record carries its organization, source file, and original row number. The API container applies migrations on startup; direct local API runs must execute `alembic upgrade head` from `apps/api`.

## Schema rules for later milestones

- Change schema through reviewed Alembic migrations.
- Use `NUMERIC`/`Decimal` for monetary values and store currency explicitly.
- Add organization ownership, foreign keys, constraints, and indexes to organization-owned records.
- Preserve immutable source records and lineage for normalized financial data.

Raw CSV/XLSX bytes are currently stored in the database for the small, size-limited MVP flow. Revisit object storage before scaling file volume. Source files are not editable through the API. Records use `NUMERIC(18,2)` and explicit three-letter workspace currency; currency cannot change after records are imported to prevent mixing units in summary totals.
