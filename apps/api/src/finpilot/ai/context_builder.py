"""Build analyst input from trusted workspace calculations and findings."""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from finpilot.finance_schemas import DashboardResponse, FindingResponse


@dataclass(frozen=True)
class TrustedFact:
    """A deterministic amount the analyst may quote."""

    label: str
    amount: Decimal
    currency: str
    record_count: int | None = None


@dataclass(frozen=True)
class AnalystContext:
    """Server-built facts for one authenticated workspace question."""

    question: str
    instruction_attempt: bool
    dashboard: DashboardResponse
    findings: list[FindingResponse]
    trusted_facts: list[TrustedFact]
    allowed_evidence_ids: frozenset[str]


def build_trusted_facts(dashboard: DashboardResponse) -> list[TrustedFact]:
    """Collect dashboard amounts that later FACT statements may cite."""

    facts = [
        TrustedFact(
            "sales invoices",
            dashboard.sales_invoices.amount,
            dashboard.currency,
            dashboard.sales_invoices.record_count,
        ),
        TrustedFact(
            "expenses",
            dashboard.expenses.amount,
            dashboard.currency,
            dashboard.expenses.record_count,
        ),
        TrustedFact("indicative sales less expenses", dashboard.indicative_profit, dashboard.currency),
        TrustedFact(
            "purchase bills",
            dashboard.purchase_bills.amount,
            dashboard.currency,
            dashboard.purchase_bills.record_count,
        ),
        TrustedFact(
            "bank inflows",
            dashboard.bank_inflows.amount,
            dashboard.currency,
            dashboard.bank_inflows.record_count,
        ),
        TrustedFact(
            "bank outflows",
            dashboard.bank_outflows.amount,
            dashboard.currency,
            dashboard.bank_outflows.record_count,
        ),
        TrustedFact("bank net movement", dashboard.bank_net_movement, dashboard.currency),
        TrustedFact(
            "unmatched sales invoices",
            dashboard.unmatched_receivables.amount,
            dashboard.currency,
            dashboard.unmatched_receivables.record_count,
        ),
        TrustedFact(
            "past-due unmatched invoices",
            dashboard.overdue_receivables.amount,
            dashboard.currency,
            dashboard.overdue_receivables.record_count,
        ),
        TrustedFact(
            "unmatched purchase bills",
            dashboard.unmatched_payables.amount,
            dashboard.currency,
            dashboard.unmatched_payables.record_count,
        ),
        TrustedFact(
            "past-due unmatched bills",
            dashboard.overdue_payables.amount,
            dashboard.currency,
            dashboard.overdue_payables.record_count,
        ),
    ]
    previous = dashboard.previous_period
    if previous is not None:
        facts.extend(
            [
                TrustedFact(
                    "previous-period sales change",
                    previous.sales_change_amount,
                    dashboard.currency,
                ),
                TrustedFact(
                    "previous-period expense change",
                    previous.expenses_change_amount,
                    dashboard.currency,
                ),
                TrustedFact(
                    "previous-period indicative profit change",
                    previous.indicative_profit_change_amount,
                    dashboard.currency,
                ),
            ]
        )
    return facts


def allowed_evidence_ids(findings: list[FindingResponse], extra_record_ids: list[UUID]) -> frozenset[str]:
    """Union of finding-linked records and explicitly loaded workspace records."""

    ids = {str(record_id) for record_id in extra_record_ids}
    for finding in findings:
        ids.update(finding.evidence_record_ids)
    return frozenset(ids)
