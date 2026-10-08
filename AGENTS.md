# Agent guidance

- Read the relevant `skills/*/SKILL.md` and `docs/*` before changing finance, data-ingestion, reconciliation, AI, evidence, or security behavior.
- Keep financial calculations deterministic, explicit about units/currency/period, and covered by focused tests.
- Preserve source provenance for financial facts; do not invent values or silently fill missing data.
- Treat user-provided financial data and credentials as sensitive. Do not log secrets or expose one user's data to another.
- Keep shared contracts in `packages/types`; avoid duplicating API shapes across apps.
- Update the relevant documentation when changing architecture, API behavior, data models, or security controls.
- Do not add dependencies or external integrations without a concrete need.
