# API

All application endpoints use the `/api/v1` prefix. Authentication uses an opaque, server-side browser session in an HttpOnly cookie. Mutating authenticated requests require the synchronizer token returned by `/auth/login`, `/auth/register`, or `/auth/me` in `X-CSRF-Token`.

## Operations

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/healthz` | Process liveness |
| `GET` | `/readyz` | Database connectivity readiness |

## Authentication

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Create an account and its first owner workspace |
| `POST` | `/api/v1/auth/login` | Authenticate and issue a session |
| `GET` | `/api/v1/auth/me` | Return current user and memberships; rotate CSRF token |
| `POST` | `/api/v1/auth/logout` | Revoke current session (CSRF token required) |

Registration accepts `email`, a 12–128 character `password`, and `organization_name`. Login accepts `email` and `password`. Duplicate registration returns `409`; invalid credentials return a generic `401`.

## Organizations and membership

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/organizations` | List the caller's organizations |
| `POST` | `/api/v1/organizations` | Create an organization (CSRF token required) |
| `GET` | `/api/v1/organizations/{organization_id}` | Read an organization if the caller is a member |
| `GET` | `/api/v1/organizations/{organization_id}/members` | List its members |
| `POST` | `/api/v1/organizations/{organization_id}/members` | Add an existing account (owner/admin) |
| `PATCH` | `/api/v1/organizations/{organization_id}/members/{user_id}` | Change an assignable role (owner/admin) |
| `DELETE` | `/api/v1/organizations/{organization_id}/members/{user_id}` | Remove a non-owner member (owner/admin) |

Supported roles are `owner`, `admin`, `finance_user`, and `viewer`. Owners alone assign admins. Admins can manage finance users and viewers. Owner transfer/removal and invitations are not implemented. A non-member receives `404` for organization-scoped reads.

Interactive development docs are available at `/docs`.

## Workspace finance profile and imports

| Method | Path | Purpose |
| --- | --- | --- |
| `PATCH` | `/api/v1/organizations/{organization_id}` | Update business profile (owner/admin) |
| `PUT` | `/api/v1/organizations/{organization_id}/imports?source_type=...` | Upload CSV or XLSX and get a row validation preview |
| `POST` | `/api/v1/organizations/{organization_id}/imports/{source_file_id}/process` | Import valid rows after explicit confirmation |
| `GET` | `/api/v1/organizations/{organization_id}/imports` | List uploaded files without exposing raw contents |
| `GET` | `/api/v1/organizations/{organization_id}/records` | List normalized records with provenance; supports optional `record_type`, inclusive `start_date`/`end_date`, `limit`, and `offset` |
| `GET` | `/api/v1/organizations/{organization_id}/records/{record_id}/evidence` | Read the original CSV row or worksheet row for a record |
| `GET` | `/api/v1/organizations/{organization_id}/dashboard` | Deterministic totals across all imported records; supports optional inclusive `start_date`/`end_date` |
| `GET` | `/api/v1/organizations/{organization_id}/brief?start_date=...&end_date=...` | Deterministic period summary, linked findings, and review actions |

Supported `source_type` values: `bank_transaction`, `sales_invoice`, `purchase_bill`, `expense`. CSVs must be UTF-8; XLSX imports read the first visible worksheet. Both formats are limited to 5 MB and 10,000 data rows; XLSX expanded archive contents are capped at 50 MiB. All types require `date`, `description`, and `amount`. Bank files also require `direction` (`credit`/`debit`) or debit/credit columns. Optional columns include `due_date`, `reference`, and `counterparty`. The API stores the original file, reports row-level errors, and only imports valid rows when explicitly requested. Duplicate file bytes within a workspace return `409`. Formula cells are not evaluated; only a cached value stored in the file can be read.

The dashboard also returns `indicative_profit`, defined as sales invoice totals minus expense record totals for the selected dates, and a basis note. It is an imported-data indicator, not an accounting profit calculation. Bank net movement is inflows minus outflows and is not a cash balance.

It returns unmatched sales invoice and purchase bill totals as of `end_date` (or the current UTC date when omitted), plus past-due subsets where due date is earlier than that date. A record is treated as settled only when a human-confirmed exact bank match exists by the as-of date. These are indicative unmatched amounts, not verified receivable/payable balances; unimported payments and partial payments are not accounted for.

When both date bounds are supplied, the dashboard includes `previous_period` for the immediately preceding date range of equal inclusive length. Sales, expense, and indicative-profit changes are current minus prior. Percentages divide by the absolute prior amount and are `null` when the prior amount is zero.

The finance brief requires both date bounds. It includes findings with evidence records dated in that range and creates action items from open or in-review findings. It is a deterministic summary; it does not use AI or provide accounting advice. The workspace UI can display up to ten cited source rows for a finding at once; each row is fetched through the tenant-scoped evidence endpoint.

## Reconciliation and findings

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/organizations/{organization_id}/reconciliation/run` | Generate deterministic candidate matches and findings |
| `GET` | `/api/v1/organizations/{organization_id}/reconciliation/matches` | List candidates with confidence reasons and source records |
| `PATCH` | `/api/v1/organizations/{organization_id}/reconciliation/matches/{match_id}` | Confirm or dismiss a candidate after human review |
| `GET` | `/api/v1/organizations/{organization_id}/findings` | List unmatched, ambiguous, and duplicate review items |
| `PATCH` | `/api/v1/organizations/{organization_id}/findings/{finding_id}` | Set finding status to `open`, `in_review`, `resolved`, or `dismissed` |

The first matcher only suggests exact-amount records with compatible types and dates (or an exact reference). It does not match partial payments and never auto-confirms. A confirmed match reserves both records so another confirmed match cannot reuse either side. Every finding contains record IDs that can be resolved through the evidence endpoint.

Date filters use ISO `YYYY-MM-DD` values and include both endpoints. Supplying `start_date` after `end_date` returns `422`. Date filtering applies to dashboard metrics and the records list; reconciliation and findings remain workspace-wide.
