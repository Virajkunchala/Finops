# FinPilot Testing Skill

## Testing philosophy

Financial correctness is more important than test quantity.

## Unit tests

Required for:

- financial calculations
- amount parsing
- date parsing
- aging
- reconciliation
- duplicate detection
- variance calculations

## Integration tests

Required for:

- file ingestion
- database persistence
- reconciliation workflow
- findings generation
- authentication

## E2E test

Maintain one complete happy-path workflow:

```text
Create organization
 ↓
Upload bank CSV
 ↓
Upload invoice CSV
 ↓
Upload expense CSV
 ↓
Process
 ↓
Dashboard
 ↓
Reconciliation
 ↓
Findings
 ↓
Ask Finance
 ↓
Evidence
 ↓
Resolve finding
```

## Security tests

At minimum:

- User A cannot access User B's organization.
- Viewer cannot perform owner actions.
- Unauthorized API requests fail.
- Invalid files are rejected safely.

## AI tests

Do not test AI by exact prose matching.

Test:

- schema validity
- evidence IDs
- absence of unsupported claims
- correct use of structured financial facts
- behavior when evidence is missing