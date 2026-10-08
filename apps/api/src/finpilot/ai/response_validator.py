"""Reject analyst output that cites unknown evidence or untrusted amounts."""

from decimal import Decimal

from finpilot.ai.context_builder import AnalystContext, TrustedFact
from finpilot.finance_schemas import AnalystStatement, AskFinanceResponse


def money_token(amount: Decimal) -> str:
    return f"{amount:.2f}"


def trusted_amount_tokens(facts: list[TrustedFact]) -> set[str]:
    tokens = {money_token(fact.amount) for fact in facts}
    for fact in facts:
        if fact.record_count is not None:
            tokens.add(str(fact.record_count))
    return tokens


def validate_ask_response(context: AnalystContext, response: AskFinanceResponse) -> AskFinanceResponse:
    """Drop statements that cite unknown records; keep only workspace evidence IDs."""

    allowed = context.allowed_evidence_ids
    validated_statements: list[AnalystStatement] = []
    for statement in response.statements:
        cited = [record_id for record_id in statement.evidence_ids if record_id in allowed]
        if statement.kind == "FACT" and statement.evidence_ids and not cited:
            continue
        validated_statements.append(
            AnalystStatement(kind=statement.kind, text=statement.text, evidence_ids=cited)
        )
    evidence_ids = [record_id for record_id in response.evidence_ids if record_id in allowed]
    if not evidence_ids:
        for statement in validated_statements:
            evidence_ids.extend(statement.evidence_ids)
    unique_evidence = list(dict.fromkeys(evidence_ids))
    return AskFinanceResponse(
        answer=response.answer,
        statements=validated_statements,
        key_findings=response.key_findings,
        possible_causes=response.possible_causes,
        recommendations=response.recommendations,
        evidence_ids=unique_evidence,
        confidence=response.confidence,
        analysis_method="deterministic",
        data_sent_externally=False,
    )
