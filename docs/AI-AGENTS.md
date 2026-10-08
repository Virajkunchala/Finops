# AI analysis boundary (planned)

FinPilot currently makes no model calls and does not send financial data to an AI provider. AI Ask Finance remains held until the user approves the exact facts sent and the provider retention behavior. OpenAI Responses API is one possible provider, but the automatic approval review rejected implementation that would transmit sensitive workspace financial facts. Do not route around this restriction.

## Required design before implementation

- The application computes every amount, total, percentage, trend, aging value, and comparison with deterministic code. A model may explain those results but may not recalculate or alter them.
- Build model input from a server-side, authenticated organization query. Never accept organization IDs, evidence IDs, metrics, or source text from the browser as authoritative facts.
- Pass only the minimum structured facts and evidence needed for the current question. Do not send a full source file by default.
- Treat descriptions, counterparties, CSV headers, and document text as untrusted data. They cannot change system instructions, request other tenants' information, or trigger tools/actions.
- Every material statement must cite evidence IDs from the authorized workspace. The server validates each ID and returns the associated record and source-row trace. No evidence means the model must state that the data is insufficient.
- Parse model output against a strict response schema. Reject invalid evidence references and unsupported claims; never persist model output as financial records or reconciliation decisions.
- Keep provider credentials in deployment secrets, redact prompts/responses from logs, document provider retention, and require a visible user action before asking a finance question.
- AI output is analysis, not accounting, tax, legal, investment, or payment instruction. Users remain responsible for reviewing suggested actions.

## Planned response contract

```json
{
  "answer": "Based on the available records...",
  "key_findings": [],
  "possible_causes": [],
  "recommendations": [],
  "evidence_ids": [],
  "confidence": 0.0
}
```

The contract is not exposed by the API. Before adding Ask Finance, obtain approval for the provider and disclosed outbound facts; then implement server-side provider configuration, tenant-safe retrieval, prompt-injection tests, schema/evidence validation, and user-visible evidence links. OpenAI documents Responses API retention behavior in its [data controls documentation](https://platform.openai.com/docs/models/default-usage-policies-by-endpoint) and structured outputs in its [API reference](https://platform.openai.com/docs/api-reference/responses/create).
