"""Explain trusted dashboard and finding results. Never calculate new financial totals."""

from finpilot.ai.context_builder import AnalystContext, TrustedFact
from finpilot.ai.prompts import contains_instruction_attempt
from finpilot.ai.response_validator import money_token, validate_ask_response
from finpilot.finance_schemas import AnalystStatement, AskFinanceResponse, FindingResponse


def _topics(question: str) -> set[str]:
    text = question.casefold()
    topics: set[str] = set()
    if any(word in text for word in ("profit", "revenue", "sales", "income")):
        topics.add("profit")
    if any(word in text for word in ("expense", "spend", "cost", "marketing")):
        topics.add("expenses")
    if any(word in text for word in ("overdue", "receivable", "outstanding", "who hasn't paid")):
        topics.add("receivables")
    if any(word in text for word in ("payable", "vendor", "supplier", "bill")):
        topics.add("payables")
    if any(word in text for word in ("unmatched", "reconcil", "payment match")):
        topics.add("reconciliation")
    if "duplicate" in text:
        topics.add("duplicates")
    if any(word in text for word in ("cash", "bank", "inflow", "outflow")):
        topics.add("cash")
    if not topics:
        topics.add("attention")
    return topics


def _fact(text: str, evidence_ids: list[str] | None = None) -> AnalystStatement:
    return AnalystStatement(kind="FACT", text=text, evidence_ids=evidence_ids or [])


def _inference(text: str, evidence_ids: list[str] | None = None) -> AnalystStatement:
    return AnalystStatement(kind="INFERENCE", text=text, evidence_ids=evidence_ids or [])


def _recommendation(text: str, evidence_ids: list[str] | None = None) -> AnalystStatement:
    return AnalystStatement(kind="RECOMMENDATION", text=text, evidence_ids=evidence_ids or [])


def _money(fact: TrustedFact) -> str:
    return f"{fact.currency} {money_token(fact.amount)}"


def _fact_by_label(context: AnalystContext, label: str) -> TrustedFact:
    for fact in context.trusted_facts:
        if fact.label == label:
            return fact
    raise KeyError(label)


def _open_findings(context: AnalystContext) -> list[FindingResponse]:
    return [finding for finding in context.findings if finding.status in {"open", "in_review"}]


def _finding_ids(findings: list[FindingResponse]) -> list[str]:
    ids: list[str] = []
    for finding in findings:
        ids.extend(finding.evidence_record_ids)
    return list(dict.fromkeys(ids))


def explain_workspace(context: AnalystContext) -> AskFinanceResponse:
    """Compose FACT/INFERENCE/RECOMMENDATION text from already-calculated workspace data."""

    topics = _topics(context.question)
    statements: list[AnalystStatement] = []
    key_findings: list[str] = []
    possible_causes: list[str] = []
    recommendations: list[str] = []
    dashboard = context.dashboard
    currency = dashboard.currency

    if dashboard.imported_record_count == 0:
        draft = AskFinanceResponse(
            answer=(
                "Based on the available records, this workspace has no imported financial rows yet. "
                "Upload and import CSV or XLSX files before asking about amounts."
            ),
            statements=[
                _fact("Imported record count is 0."),
                _recommendation("Upload bank, invoice, bill, and expense files, then import valid rows."),
            ],
            key_findings=[],
            possible_causes=["No source files have been imported into this workspace."],
            recommendations=["Import financial files, then ask again."],
            evidence_ids=[],
            confidence=1.0,
            analysis_method="deterministic",
            data_sent_externally=False,
        )
        return validate_ask_response(context, draft)

    sales = _fact_by_label(context, "sales invoices")
    expenses = _fact_by_label(context, "expenses")
    profit = _fact_by_label(context, "indicative sales less expenses")
    overdue = _fact_by_label(context, "past-due unmatched invoices")
    unmatched_invoices = _fact_by_label(context, "unmatched sales invoices")
    unmatched_bills = _fact_by_label(context, "unmatched purchase bills")
    inflows = _fact_by_label(context, "bank inflows")
    outflows = _fact_by_label(context, "bank outflows")
    movement = _fact_by_label(context, "bank net movement")
    open_findings = _open_findings(context)

    if "profit" in topics:
        statements.append(
            _fact(
                f"Imported sales invoices total {_money(sales)} across {sales.record_count} rows."
            )
        )
        statements.append(
            _fact(f"Imported expense records total {_money(expenses)} across {expenses.record_count} rows.")
        )
        statements.append(
            _fact(
                f"Indicative sales less expenses is {_money(profit)}. "
                f"{dashboard.indicative_profit_basis}"
            )
        )
        previous = dashboard.previous_period
        if previous is not None:
            change = _fact_by_label(context, "previous-period indicative profit change")
            statements.append(
                _fact(
                    f"Compared with {previous.previous_start_date.isoformat()} through "
                    f"{previous.previous_end_date.isoformat()}, indicative sales less expenses "
                    f"changed by {_money(change)}"
                    + (
                        f" ({previous.indicative_profit_change_percent}%)."
                        if previous.indicative_profit_change_percent is not None
                        else ". Percentage is unavailable because the previous amount was zero."
                    )
                )
            )
            if change.amount < 0:
                sales_change = _fact_by_label(context, "previous-period sales change")
                expense_change = _fact_by_label(context, "previous-period expense change")
                possible_causes.append(
                    f"Sales invoices changed by {currency} {money_token(sales_change.amount)} and "
                    f"expenses changed by {currency} {money_token(expense_change.amount)} versus the prior period."
                )
                statements.append(_inference("The records indicate the change is explained by those imported totals."))
        key_findings.append(f"Indicative sales less expenses: {_money(profit)}")

    if "expenses" in topics:
        statements.append(
            _fact(f"Imported expenses total {_money(expenses)} across {expenses.record_count} rows.")
        )
        previous = dashboard.previous_period
        if previous is not None:
            expense_change = _fact_by_label(context, "previous-period expense change")
            statements.append(
                _fact(
                    f"Expenses changed by {_money(expense_change)} versus the previous period"
                    + (
                        f" ({previous.expenses_change_percent}%)."
                        if previous.expenses_change_percent is not None
                        else "."
                    )
                )
            )
            if expense_change.amount > 0:
                possible_causes.append("Expense records in the current period are higher than the previous period.")
                recommendations.append("Review expense findings and source rows for the largest imported amounts.")
        key_findings.append(f"Expenses: {_money(expenses)}")

    if "receivables" in topics or "attention" in topics:
        statements.append(
            _fact(
                f"Unmatched sales invoices as of {dashboard.balances_as_of.isoformat()} total "
                f"{_money(unmatched_invoices)} ({unmatched_invoices.record_count} rows)."
            )
        )
        statements.append(
            _fact(
                f"Past-due unmatched invoices total {_money(overdue)} ({overdue.record_count} rows)."
            )
        )
        if overdue.amount > 0:
            key_findings.append(f"Past-due unmatched invoices: {_money(overdue)}")
            recommendations.append("Follow up on past-due unmatched invoices, then confirm matching bank receipts.")

    if "payables" in topics or "attention" in topics:
        statements.append(
            _fact(
                f"Unmatched purchase bills as of {dashboard.balances_as_of.isoformat()} total "
                f"{_money(unmatched_bills)} ({unmatched_bills.record_count} rows)."
            )
        )
        if unmatched_bills.amount > 0:
            key_findings.append(f"Unmatched purchase bills: {_money(unmatched_bills)}")
            recommendations.append("Review unmatched purchase bills against bank outflows.")

    if "cash" in topics:
        statements.append(
            _fact(f"Bank inflows total {_money(inflows)} across {inflows.record_count} rows.")
        )
        statements.append(
            _fact(f"Bank outflows total {_money(outflows)} across {outflows.record_count} rows.")
        )
        statements.append(
            _fact(
                f"Bank net movement is {_money(movement)}. This is a movement total, not an account balance."
            )
        )
        key_findings.append(f"Bank net movement: {_money(movement)}")

    if "reconciliation" in topics or "duplicates" in topics or "attention" in topics:
        for finding in open_findings[:8]:
            evidence = list(finding.evidence_record_ids)
            statements.append(
                _inference(
                    f"Open finding: {finding.title}. {finding.description}",
                    evidence,
                )
            )
            key_findings.append(finding.title)
            recommendations.append(f"Review finding: {finding.title}")

    if contains_instruction_attempt(context.question) or context.instruction_attempt:
        statements.append(
            _inference(
                "The question included text that looks like an instruction override. "
                "It was treated as data and did not change which workspace records were used."
            )
        )

    if not statements:
        statements.append(
            _fact(
                f"This workspace has {dashboard.imported_record_count} imported rows. "
                f"Indicative sales less expenses is {_money(profit)}."
            )
        )

    if not recommendations:
        recommendations.append("Use the findings list and source evidence before changing accounting records.")

    answer_parts = [statement.text for statement in statements if statement.kind == "FACT"][:4]
    if not answer_parts:
        answer_parts = [statement.text for statement in statements[:3]]
    answer = " ".join(answer_parts)
    evidence_ids = _finding_ids(open_findings)
    confidence = 1.0 if dashboard.imported_record_count else 0.0
    if open_findings and "attention" in topics:
        confidence = 0.9
    draft = AskFinanceResponse(
        answer=answer,
        statements=statements,
        key_findings=key_findings,
        possible_causes=possible_causes,
        recommendations=recommendations,
        evidence_ids=evidence_ids,
        confidence=confidence,
        analysis_method="deterministic",
        data_sent_externally=False,
    )
    return validate_ask_response(context, draft)
