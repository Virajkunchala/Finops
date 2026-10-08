"""Deterministic, evidence-backed reconciliation suggestions and findings."""

import hashlib
import re
from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from finpilot.finance_schemas import ReconciliationRunResponse
from finpilot.models import FinancialRecord, Finding, ReconciliationMatch

_TARGETS = {"credit": {"sales_invoice"}, "debit": {"purchase_bill", "expense"}}


def _normalize(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").casefold())


def _fingerprint(kind: str, record_ids: list[UUID]) -> str:
    stable_ids = sorted(str(value) for value in record_ids)
    return hashlib.sha256(":".join([kind, *stable_ids]).encode()).hexdigest()


def score_pair(bank: FinancialRecord, target: FinancialRecord) -> tuple[Decimal, list[str]] | None:
    """Return a confidence and reasons only for exact-amount plausible pairs."""

    if bank.record_type != "bank_transaction" or target.record_type not in _TARGETS.get(
        bank.direction or "", set()
    ):
        return None
    if bank.currency != target.currency or bank.amount != target.amount:
        return None
    reasons = ["amount exactly matched"]
    if _normalize(bank.reference) and _normalize(bank.reference) == _normalize(target.reference):
        return Decimal("0.995"), [*reasons, "reference number exactly matched"]
    days_apart = abs((bank.record_date - target.record_date).days)
    if (
        _normalize(bank.counterparty)
        and _normalize(bank.counterparty) == _normalize(target.counterparty)
        and days_apart <= 30
    ):
        return Decimal("0.930"), [
            *reasons,
            "counterparty exactly matched",
            f"dates were {days_apart} days apart",
        ]
    if days_apart <= 3:
        return Decimal("0.900"), [*reasons, f"dates were {days_apart} days apart"]
    if days_apart <= 30:
        return Decimal("0.800"), [*reasons, f"dates were {days_apart} days apart"]
    return None


def reconcile_workspace(db: Session, organization_id: UUID) -> ReconciliationRunResponse:
    """Recompute review suggestions; never auto-confirm or delete source records."""

    db.execute(
        delete(ReconciliationMatch).where(
            ReconciliationMatch.organization_id == organization_id,
            ReconciliationMatch.status == "suggested",
        )
    )
    records = db.scalars(
        select(FinancialRecord)
        .where(FinancialRecord.organization_id == organization_id)
        .order_by(FinancialRecord.record_date, FinancialRecord.source_row_number)
    ).all()
    old_matches = db.scalars(
        select(ReconciliationMatch).where(ReconciliationMatch.organization_id == organization_id)
    ).all()
    old_status = {(m.bank_record_id, m.matched_record_id): m.status for m in old_matches}
    banks = [r for r in records if r.record_type == "bank_transaction"]
    target_index: dict[tuple[str, str, Decimal], list[FinancialRecord]] = defaultdict(list)
    for record in records:
        if record.record_type != "bank_transaction":
            target_index[(record.record_type, record.currency, record.amount)].append(record)
    candidates: dict[UUID, list[FinancialRecord]] = {}
    new_matches: list[ReconciliationMatch] = []
    for bank in banks:
        scored_options: list[tuple[FinancialRecord, Decimal, list[str]]] = []
        target_types = _TARGETS.get(bank.direction or "", set())
        possible_targets = [
            target
            for record_type in target_types
            for target in target_index.get((record_type, bank.currency, bank.amount), [])
        ]
        for target in possible_targets:
            scored = score_pair(bank, target)
            if scored is None:
                continue
            if old_status.get((bank.id, target.id)) != "dismissed":
                confidence, reasons = scored
                scored_options.append((target, confidence, reasons))
        best_confidence = max((option[1] for option in scored_options), default=None)
        best_options = [option for option in scored_options if option[1] == best_confidence][:5]
        candidates[bank.id] = [option[0] for option in best_options]
        for target, confidence, reasons in best_options:
            if old_status.get((bank.id, target.id)) is None:
                new_matches.append(
                    ReconciliationMatch(
                        organization_id=organization_id,
                        bank_record_id=bank.id,
                        matched_record_id=target.id,
                        confidence=confidence,
                        reasons=reasons,
                        status="suggested",
                    )
                )
    db.add_all(new_matches)

    findings = {
        finding.fingerprint: finding
        for finding in db.scalars(
            select(Finding).where(Finding.organization_id == organization_id)
        ).all()
    }
    for bank in banks:
        possible = candidates[bank.id]
        if not possible:
            _create_finding(
                db,
                organization_id,
                findings,
                "UNMATCHED_BANK_TRANSACTION",
                [bank.id],
                "Bank transaction needs review",
                "No exact-amount invoice or expense record with a compatible date was found.",
                bank.amount,
                bank.currency,
            )
        elif len(possible) > 1:
            _create_finding(
                db,
                organization_id,
                findings,
                "AMBIGUOUS_RECONCILIATION",
                [bank.id, *(record.id for record in possible)],
                "More than one record may match this bank transaction",
                "Several records match deterministic amount and date checks. "
                "Review candidates before confirming one.",
                bank.amount,
                bank.currency,
            )

    duplicate_groups: dict[tuple[object, ...], list[FinancialRecord]] = defaultdict(list)
    for bank in banks:
        shared = (bank.record_date, bank.amount, bank.currency, bank.direction)
        reference = _normalize(bank.reference)
        description = _normalize(bank.description)
        if reference:
            duplicate_groups[(*shared, "reference", reference)].append(bank)
        if description:
            duplicate_groups[(*shared, "description", description)].append(bank)
    duplicate_candidate_count = 0
    for group in duplicate_groups.values():
        if len(group) < 2:
            continue
        duplicate_candidate_count += 1
        record_ids = [record.id for record in group]
        _create_finding(
            db,
            organization_id,
            findings,
            "POSSIBLE_DUPLICATE_BANK_TRANSACTION",
            record_ids,
            "Possible duplicate bank transactions",
            f"{len(group)} rows share a date, amount, direction, and reference or description. "
            "Verify before taking action.",
            group[0].amount,
            group[0].currency,
        )

    db.commit()
    return ReconciliationRunResponse(
        suggested_match_count=len(new_matches),
        unmatched_bank_transaction_count=sum(not candidates[bank.id] for bank in banks),
        duplicate_candidate_count=duplicate_candidate_count,
    )


def _create_finding(
    db: Session,
    organization_id: UUID,
    findings: dict[str, Finding],
    finding_type: str,
    record_ids: list[UUID],
    title: str,
    description: str,
    amount: Decimal,
    currency: str,
) -> None:
    fingerprint = _fingerprint(finding_type, record_ids)
    if fingerprint in findings:
        return
    finding = Finding(
        organization_id=organization_id,
        fingerprint=fingerprint,
        finding_type=finding_type,
        severity="medium",
        title=title,
        description=description,
        amount=amount,
        currency=currency,
        evidence_record_ids=[str(record_id) for record_id in record_ids[:100]],
        status="open",
    )
    db.add(finding)
    findings[fingerprint] = finding
