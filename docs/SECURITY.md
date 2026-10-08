# Security

## Local and identity controls

- Configuration comes from environment variables; `.env` is local-only and must not be committed.
- The API readiness endpoint returns a generic unavailable response and does not reveal database errors or connection details.
- The API exposes health/readiness plus protected identity, workspace, import, finance, reconciliation, and evidence endpoints.
- PostgreSQL is bound to the local Compose network by default; do not publish it publicly.
- Use non-production credentials for local development. Rotate credentials and use a managed secret store before deployment.

## Security work still needed before public launch

Rate limiting, email verification, password reset, invitations, and MFA are not implemented. Uploaded content is untrusted and must never be treated as instructions.

## Review checklist for later changes

- Validate all untrusted input at service boundaries.
- Enforce authorization server-side for each protected resource.
- Scope organization-owned records to the authenticated membership, never to a client-supplied organization ID.
- Keep credentials, tokens, and unnecessary financial details out of logs and source control.
- Add tests for access boundaries and safe failure behavior.
# M1 identity controls

- Passwords are hashed with Argon2id through `pwdlib`; plaintext passwords are never stored.
- Sessions use random opaque tokens. Only SHA-256 token digests are stored, and sessions expire and can be revoked server-side.
- The browser session cookie is HttpOnly, SameSite=Lax, path `/`, and Secure by default. Local HTTP development explicitly sets `COOKIE_SECURE=false` and uses a non-`__Host-` cookie name.
- Cookie-authenticated state changes require a synchronizer CSRF token in `X-CSRF-Token`; browser login/register requests also reject an untrusted `Origin`. CORS allows only the configured frontend origin.
- Organization endpoints resolve the caller's membership on the server. Organization identifiers alone do not grant access; non-member reads return 404.
- Roles are enforced on member-management routes. Owners can manage admins and lower roles; admins can manage finance users/viewers but cannot assign admins.

M1 does not yet include login rate limiting, email verification, password reset, invitation delivery, or MFA. Add these controls before exposing account creation to the public internet. Use HTTPS and secure production secrets.

## M2 finance data controls

- CSV and XLSX uploads are limited to 5 MB and 10,000 data rows; XLSX expanded archive contents are capped. The first visible worksheet is read as data; macros and formulas are never executed.
- Uploads and all financial data endpoints resolve workspace membership server-side. Changes require CSRF protection and an owner, admin, or finance-user role.
- Uploaded bytes are staged with a SHA-256 digest and row-level validation issues. Only valid rows are normalized after explicit confirmation; each imported row retains its source-file ID and original row number.
- Reconciliation output is a review suggestion. It never modifies or deletes source records and never auto-confirms a match.
- Evidence returns only a requested original row after verifying membership in that row's workspace.
- Date filters do not change tenant scope. Reconciliation and findings remain workspace-wide even when dashboard metrics and record lists are filtered.

M2 stores bounded raw file bytes in the relational database. Move these sensitive originals to controlled object storage when scaling beyond the local MVP flow.
