# Evidence and Traceability Skill

## Purpose

Ensure every important AI conclusion can be traced back to source records.

## Evidence hierarchy

Prefer:

1. Original source record
2. Normalized record
3. Deterministic calculation
4. Derived finding
5. AI interpretation

## Example

```text
AI claim
 ↓
Finding
 ↓
Calculation
 ↓
Transactions
 ↓
Source file
 ↓
Source row
```

## Every evidence record should support

- entity type
- entity ID
- source ID
- relevant field
- explanation

## UI

Users should be able to select:

"View evidence"

and see the underlying financial records.

## Rule

No evidence = no strong financial claim.