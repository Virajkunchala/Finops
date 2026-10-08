# Financial Reconciliation Skill

## Purpose

Implement deterministic transaction reconciliation.

## Matching hierarchy

Prefer strongest signals first:

1. Exact reference/invoice number
2. Exact amount + compatible date
3. Exact amount + customer/vendor
4. Amount + description similarity
5. Fuzzy matching

## Match states

```text
MATCHED
PARTIAL_MATCH
UNMATCHED
DUPLICATE
MANUAL_REVIEW
```

## Confidence

Confidence must be explainable.

Example:

```json
{
  "confidence": 0.96,
  "reasons": [
    "invoice number matched",
    "amount matched",
    "payment date within expected window"
  ]
}
```

## Never

Do not automatically reconcile purely because an LLM says two records look related.

## Partial payments

Support:

```text
Invoice: ₹100,000
Payment: ₹60,000

Status:
PARTIAL_MATCH
Outstanding:
₹40,000
```

## Duplicate detection

Duplicates are candidates.

Never delete automatically.

## Testing

Every reconciliation algorithm requires deterministic fixture tests.