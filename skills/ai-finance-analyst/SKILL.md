# AI Finance Analyst Skill

## Purpose

Build AI features that analyze structured financial information safely.

## AI receives

- financial metrics
- trends
- findings
- transaction evidence
- reconciliation results

## AI does not calculate

The application calculates:

- totals
- percentages
- balances
- aging
- variances

The AI explains them.

## Required response structure

```json
{
  "answer": "...",
  "key_findings": [],
  "possible_causes": [],
  "recommendations": [],
  "evidence_ids": [],
  "confidence": 0.0
}
```

## Evidence requirement

Every material claim must reference evidence.

## Uncertainty

Use:

- "Based on the available data..."
- "The records indicate..."
- "This appears consistent with..."

when appropriate.

Do not use certainty where evidence is incomplete.

## Financial advice

Do not present speculative financial recommendations as guaranteed outcomes.

## Prompt design

Prompts must clearly define:

- role
- available data
- task
- constraints
- output schema
- evidence requirements

Never ask the model to "figure everything out" from raw data.