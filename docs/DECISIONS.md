# Architecture Decision Records

## ADR-001 — PostgreSQL

### Decision

Use PostgreSQL as the primary relational database.

### Reason

Financial data is relational and requires:

- transactions
- constraints
- indexes
- joins
- reliable decimal arithmetic
- transactional consistency

---

## ADR-002 — FastAPI

### Decision

Use Python + FastAPI for backend services.

### Reason

The team already has Python expertise and the application requires:

- data processing
- financial analysis
- AI integration
- background processing

---

## ADR-003 — Deterministic Financial Calculations

### Decision

Financial calculations must be performed by application code.

### Reason

LLMs are probabilistic and must not be treated as the source of financial truth.

---

## ADR-004 — Immutable Source Data

### Decision

Raw imported data is immutable.

### Reason

Every financial conclusion must remain traceable to the original source.

---

## ADR-005 — GST Integration Deferred

### Decision

GST API integration is outside MVP scope.

### Reason

The MVP should validate the core finance operations workflow before introducing external regulatory integrations.

---

## ADR-006 — Tally/Zoho as Integrations

### Decision

FinPilot will integrate with accounting systems rather than attempt to replace them.

### Reason

FinPilot's value is intelligence, investigation, reconciliation and decision support.

---

## ADR-007 — M0 application foundation

### Decision

Use a Next.js + TypeScript + Tailwind web app, a FastAPI service, and PostgreSQL, run together with Docker Compose for local development. Keep the initial API limited to liveness and database readiness endpoints. Use SQLAlchemy with Alembic configured for future schema changes.

### Reason

This establishes the selected product stack and allows independent startup, health checks, and CI validation without introducing finance workflows or premature service boundaries.
# M1 identity decisions

- Use server-side opaque sessions in HttpOnly cookies instead of browser-stored bearer tokens. This supports server-side expiry and revocation.
- Persist only SHA-256 digests of high-entropy session and CSRF secrets; hash passwords with Argon2id.
- Use a synchronizer CSRF token for cookie-authenticated mutations and restrict browser origins through CORS plus Origin checks on authentication requests.
- Resolve every organization resource through the caller's membership. Return 404 for non-member organization reads to avoid confirming tenant existence.
- M1 member management adds existing registered users only. Invitation delivery and ownership transfer are deferred.
