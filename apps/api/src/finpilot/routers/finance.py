"""Tenant-scoped finance imports, normalized records, and summary metrics."""

import csv
import hashlib
import io
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path, PurePath
from urllib.parse import unquote
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, aliased

from finpilot.database import get_db
from finpilot.dependencies import (
    AuthContext,
    get_auth_context,
    get_organization_membership,
    require_csrf,
    require_finance_editor,
)
from finpilot.ai.context_builder import (
    AnalystContext,
    allowed_evidence_ids,
    build_trusted_facts,
)
from finpilot.ai.finance_analyst import explain_workspace
from finpilot.ai.prompts import contains_instruction_attempt, question_is_data
from finpilot.finance_schemas import (
    AskFinanceRequest,
    AskFinanceResponse,
    DashboardResponse,
    FinanceBriefResponse,
    FinancialRecordResponse,
    FindingEvidenceResponse,
    FindingResponse,
    FindingStatusUpdate,
    ImportProcessResponse,
    ImportValidationResponse,
    MatchStatusUpdate,
    MetricResponse,
    PeriodComparisonResponse,
    ReconciliationMatchResponse,
    ReconciliationRunResponse,
    RecordEvidenceResponse,
    SourceFileResponse,
    SourceFormat,
    SourceType,
    ValidationIssue,
)
from finpilot.models import (
    AIInsight,
    FinancialRecord,
    Finding,
    ReconciliationMatch,
    SourceFile,
    StagedFinancialRow,
)
from finpilot.services.imports import (
    MAX_UPLOAD_BYTES,
    CsvValidationError,
    parse_csv_rows,
    parse_xlsx_rows,
    read_xlsx_source_row,
)
from finpilot.services.reconciliation import reconcile_workspace

router = APIRouter(prefix="/api/v1/organizations", tags=["finance"])
MAX_ISSUES_IN_RESPONSE = 200


def _finding_response(row: Finding) -> FindingResponse:
    return FindingResponse(
        id=row.id,
        finding_type=row.finding_type,
        severity=row.severity,
        title=row.title,
        description=row.description,
        amount=row.amount,
        currency=row.currency,
        evidence_record_ids=row.evidence_record_ids,
        status=row.status,
        created_at=row.created_at,
    )


def _record_response(row: FinancialRecord) -> FinancialRecordResponse:
    return FinancialRecordResponse(
        id=row.id,
        source_file_id=row.source_file_id,
        source_row_number=row.source_row_number,
        record_type=SourceType(row.record_type),
        record_date=row.record_date,
        due_date=row.due_date,
        description=row.description,
        reference=row.reference,
        counterparty=row.counterparty,
        amount=row.amount,
        currency=row.currency,
        direction=row.direction,
    )


async def _read_limited_body(request: Request) -> bytes:
    """Read a request body while enforcing the upload size limit in streaming mode."""

    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="CSV files must be 5 MB or smaller")
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="CSV files must be 5 MB or smaller")
    return bytes(content)


def _filename(value: str | None) -> str:
    """Return a display-only basename; uploaded names are never used as paths."""

    decoded = unquote(value or "upload.csv").replace("\\", "/")
    name = PurePath(decoded).name.strip()
    if not name or len(name) > 255 or Path(name).suffix.casefold() not in {".csv", ".xlsx"}:
        raise HTTPException(status_code=415, detail="Upload a .csv or .xlsx file")
    if any(ord(char) < 32 for char in name):
        raise HTTPException(status_code=400, detail="The filename contains unsupported characters")
    return name


def _validation_response(
    source_file: SourceFile, rows: list[StagedFinancialRow]
) -> ImportValidationResponse:
    issues = [
        ValidationIssue(row_number=row.row_number, field=error["field"], message=error["message"])
        for row in rows
        for error in row.errors
    ]
    return ImportValidationResponse(
        source_file_id=source_file.id,
        filename=source_file.filename,
        source_format=SourceFormat(source_file.source_format),
        source_sheet=source_file.source_sheet,
        source_type=SourceType(source_file.source_type),
        status=source_file.status,
        row_count=source_file.row_count,
        valid_row_count=source_file.valid_row_count,
        invalid_row_count=source_file.row_count - source_file.valid_row_count,
        issues=issues[:MAX_ISSUES_IN_RESPONSE],
    )


@router.put("/{organization_id}/imports", response_model=ImportValidationResponse, status_code=201)
async def validate_import(
    organization_id: UUID,
    request: Request,
    source_type: SourceType,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
    x_file_name: str | None = Header(default=None),
) -> ImportValidationResponse:
    """Store an immutable CSV and a row-level validation preview, without importing rows."""

    _, membership = get_organization_membership(organization_id, auth, db)
    require_finance_editor(membership.role)
    filename = _filename(x_file_name)
    source_format = Path(filename).suffix.casefold().lstrip(".")
    raw_content = await _read_limited_body(request)
    try:
        if source_format == "xlsx":
            parsed_rows, row_count, source_sheet = parse_xlsx_rows(raw_content, source_type)
        else:
            parsed_rows, row_count = parse_csv_rows(raw_content, source_type)
            source_sheet = None
    except CsvValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    digest = hashlib.sha256(raw_content).hexdigest()
    existing = db.scalar(
        select(SourceFile.id).where(
            SourceFile.organization_id == organization_id, SourceFile.sha256 == digest
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=409, detail="This exact file was already uploaded to this workspace"
        )

    source_file = SourceFile(
        organization_id=organization_id,
        uploaded_by=auth.user.id,
        filename=filename,
        source_format=source_format,
        source_sheet=source_sheet,
        source_type=source_type.value,
        sha256=digest,
        raw_content=raw_content,
        size_bytes=len(raw_content),
        row_count=row_count,
        valid_row_count=sum(not errors for _, _, errors in parsed_rows),
        status="validated",
    )
    db.add(source_file)
    db.flush()
    staged_rows = [
        StagedFinancialRow(
            source_file_id=source_file.id,
            row_number=row_number,
            values=values,
            errors=errors,
            is_valid=not errors,
        )
        for row_number, values, errors in parsed_rows
    ]
    db.add_all(staged_rows)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="This file was already uploaded to this workspace"
        ) from exc
    return _validation_response(source_file, staged_rows)


@router.post(
    "/{organization_id}/imports/{source_file_id}/process",
    response_model=ImportProcessResponse,
)
def process_import(
    organization_id: UUID,
    source_file_id: UUID,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ImportProcessResponse:
    """Persist validated rows with provenance after explicit user confirmation."""

    organization, membership = get_organization_membership(organization_id, auth, db)
    require_finance_editor(membership.role)
    source_file = db.scalar(
        select(SourceFile).where(
            SourceFile.id == source_file_id,
            SourceFile.organization_id == organization_id,
        )
    )
    if source_file is None:
        raise HTTPException(status_code=404, detail="Import not found")
    if source_file.status == "imported":
        raise HTTPException(status_code=409, detail="This import has already been processed")

    staged_rows = db.scalars(
        select(StagedFinancialRow)
        .where(StagedFinancialRow.source_file_id == source_file.id)
        .order_by(StagedFinancialRow.row_number)
    ).all()
    valid_rows = [row for row in staged_rows if row.is_valid]
    records = [
        FinancialRecord(
            organization_id=organization_id,
            source_file_id=source_file.id,
            source_row_number=row.row_number,
            record_type=source_file.source_type,
            record_date=date.fromisoformat(row.values["date"] or ""),
            due_date=date.fromisoformat(row.values["due_date"]) if row.values["due_date"] else None,
            description=row.values["description"] or "",
            reference=row.values["reference"],
            counterparty=row.values["counterparty"],
            amount=Decimal(row.values["amount"] or "0"),
            currency=organization.currency,
            direction=row.values["direction"],
        )
        for row in valid_rows
    ]
    db.add_all(records)
    source_file.status = "imported"
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This import could not be processed because its records already exist",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Could not save import. Staged file is available to retry.",
        ) from exc
    return ImportProcessResponse(
        source_file_id=source_file.id,
        imported_record_count=len(records),
        skipped_invalid_rows=len(staged_rows) - len(valid_rows),
        status=source_file.status,
    )


@router.get("/{organization_id}/imports", response_model=list[SourceFileResponse])
def list_imports(
    organization_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[SourceFileResponse]:
    """List only the caller's workspace import history, never raw file contents."""

    get_organization_membership(organization_id, auth, db)
    rows = db.scalars(
        select(SourceFile)
        .where(SourceFile.organization_id == organization_id)
        .order_by(SourceFile.created_at.desc())
    ).all()
    return [
        SourceFileResponse(
            id=row.id,
            filename=row.filename,
            source_format=SourceFormat(row.source_format),
            source_sheet=row.source_sheet,
            source_type=SourceType(row.source_type),
            status=row.status,
            row_count=row.row_count,
            valid_row_count=row.valid_row_count,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/{organization_id}/records", response_model=list[FinancialRecordResponse])
def list_records(
    organization_id: UUID,
    record_type: SourceType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 250,
    offset: int = 0,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[FinancialRecordResponse]:
    """Return provenance-bearing normalized rows scoped to the authenticated organization."""

    if not 1 <= limit <= 500 or offset < 0:
        raise HTTPException(status_code=422, detail="Use limit 1–500 and a non-negative offset")
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    get_organization_membership(organization_id, auth, db)
    query = select(FinancialRecord).where(FinancialRecord.organization_id == organization_id)
    if record_type is not None:
        query = query.where(FinancialRecord.record_type == record_type.value)
    if start_date is not None:
        query = query.where(FinancialRecord.record_date >= start_date)
    if end_date is not None:
        query = query.where(FinancialRecord.record_date <= end_date)
    rows = db.scalars(
        query.order_by(FinancialRecord.record_date.desc(), FinancialRecord.source_row_number)
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        FinancialRecordResponse(
            id=row.id,
            source_file_id=row.source_file_id,
            source_row_number=row.source_row_number,
            record_type=SourceType(row.record_type),
            record_date=row.record_date,
            due_date=row.due_date,
            description=row.description,
            reference=row.reference,
            counterparty=row.counterparty,
            amount=row.amount,
            currency=row.currency,
            direction=row.direction,
        )
        for row in rows
    ]


def _metric(
    db: Session,
    organization_id: UUID,
    record_type: str,
    direction: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> MetricResponse:
    query = select(
        func.coalesce(func.sum(FinancialRecord.amount), 0), func.count(FinancialRecord.id)
    ).where(
        FinancialRecord.organization_id == organization_id,
        FinancialRecord.record_type == record_type,
    )
    if direction is not None:
        query = query.where(FinancialRecord.direction == direction)
    if start_date is not None:
        query = query.where(FinancialRecord.record_date >= start_date)
    if end_date is not None:
        query = query.where(FinancialRecord.record_date <= end_date)
    amount, count = db.execute(query).one()
    return MetricResponse(amount=Decimal(amount), currency="", record_count=count)


def _percent_change(current: Decimal, previous: Decimal) -> Decimal | None:
    """Return change relative to absolute prior value; zero prior value has no percentage."""

    if previous == 0:
        return None
    return (((current - previous) / abs(previous)) * Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def _unmatched_balance(
    db: Session,
    organization_id: UUID,
    record_type: str,
    bank_direction: str,
    as_of: date,
    overdue_only: bool = False,
) -> MetricResponse:
    bank = aliased(FinancialRecord)
    confirmed_records = (
        select(ReconciliationMatch.matched_record_id)
        .join(bank, ReconciliationMatch.bank_record_id == bank.id)
        .where(
            ReconciliationMatch.organization_id == organization_id,
            ReconciliationMatch.status == "confirmed",
            bank.record_type == SourceType.BANK_TRANSACTION.value,
            bank.direction == bank_direction,
            bank.record_date <= as_of,
        )
    )
    conditions = [
        FinancialRecord.organization_id == organization_id,
        FinancialRecord.record_type == record_type,
        FinancialRecord.record_date <= as_of,
        ~FinancialRecord.id.in_(confirmed_records),
    ]
    if overdue_only:
        conditions.extend([FinancialRecord.due_date.is_not(None), FinancialRecord.due_date < as_of])
    amount, count = db.execute(
        select(
            func.coalesce(func.sum(FinancialRecord.amount), 0),
            func.count(FinancialRecord.id),
        ).where(*conditions)
    ).one()
    return MetricResponse(amount=Decimal(amount), currency="", record_count=count)


@router.get("/{organization_id}/dashboard", response_model=DashboardResponse)
def get_dashboard(
    organization_id: UUID,
    start_date: date | None = None,
    end_date: date | None = None,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    """Calculate deterministic totals for a workspace and optional inclusive date range."""

    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")

    organization, _ = get_organization_membership(organization_id, auth, db)
    balances_as_of = end_date or datetime.now(UTC).date()
    unmatched_receivables = _unmatched_balance(
        db,
        organization_id,
        SourceType.SALES_INVOICE.value,
        "credit",
        balances_as_of,
    )
    overdue_receivables = _unmatched_balance(
        db,
        organization_id,
        SourceType.SALES_INVOICE.value,
        "credit",
        balances_as_of,
        overdue_only=True,
    )
    unmatched_payables = _unmatched_balance(
        db,
        organization_id,
        SourceType.PURCHASE_BILL.value,
        "debit",
        balances_as_of,
    )
    overdue_payables = _unmatched_balance(
        db,
        organization_id,
        SourceType.PURCHASE_BILL.value,
        "debit",
        balances_as_of,
        overdue_only=True,
    )
    sales = _metric(
        db,
        organization_id,
        SourceType.SALES_INVOICE.value,
        start_date=start_date,
        end_date=end_date,
    )
    expenses = _metric(
        db, organization_id, SourceType.EXPENSE.value, start_date=start_date, end_date=end_date
    )
    bills = _metric(
        db,
        organization_id,
        SourceType.PURCHASE_BILL.value,
        start_date=start_date,
        end_date=end_date,
    )
    inflows = _metric(
        db, organization_id, SourceType.BANK_TRANSACTION.value, "credit", start_date, end_date
    )
    outflows = _metric(
        db, organization_id, SourceType.BANK_TRANSACTION.value, "debit", start_date, end_date
    )
    totals = [
        sales,
        expenses,
        bills,
        inflows,
        outflows,
        unmatched_receivables,
        overdue_receivables,
        unmatched_payables,
        overdue_payables,
    ]
    for metric in totals:
        metric.currency = organization.currency
    previous_period: PeriodComparisonResponse | None = None
    if start_date is not None and end_date is not None:
        period_days = (end_date - start_date).days + 1
        previous_end = start_date - timedelta(days=1)
        previous_start = previous_end - timedelta(days=period_days - 1)
        previous_sales = _metric(
            db,
            organization_id,
            SourceType.SALES_INVOICE.value,
            start_date=previous_start,
            end_date=previous_end,
        )
        previous_expenses = _metric(
            db,
            organization_id,
            SourceType.EXPENSE.value,
            start_date=previous_start,
            end_date=previous_end,
        )
        previous_sales.currency = organization.currency
        previous_expenses.currency = organization.currency
        current_profit = sales.amount - expenses.amount
        previous_profit = previous_sales.amount - previous_expenses.amount
        previous_period = PeriodComparisonResponse(
            previous_start_date=previous_start,
            previous_end_date=previous_end,
            sales_invoices=previous_sales,
            expenses=previous_expenses,
            indicative_profit=previous_profit,
            sales_change_amount=sales.amount - previous_sales.amount,
            sales_change_percent=_percent_change(sales.amount, previous_sales.amount),
            expenses_change_amount=expenses.amount - previous_expenses.amount,
            expenses_change_percent=_percent_change(expenses.amount, previous_expenses.amount),
            indicative_profit_change_amount=current_profit - previous_profit,
            indicative_profit_change_percent=_percent_change(current_profit, previous_profit),
        )
    first_date, last_date, total_count = db.execute(
        select(
            func.min(FinancialRecord.record_date),
            func.max(FinancialRecord.record_date),
            func.count(FinancialRecord.id),
        ).where(
            FinancialRecord.organization_id == organization_id,
            *([FinancialRecord.record_date >= start_date] if start_date else []),
            *([FinancialRecord.record_date <= end_date] if end_date else []),
        )
    ).one()
    return DashboardResponse(
        organization_id=organization.id,
        organization_name=organization.name,
        currency=organization.currency,
        first_record_date=first_date,
        last_record_date=last_date,
        sales_invoices=sales,
        expenses=expenses,
        purchase_bills=bills,
        bank_inflows=inflows,
        bank_outflows=outflows,
        bank_net_movement=inflows.amount - outflows.amount,
        indicative_profit=sales.amount - expenses.amount,
        indicative_profit_basis=(
            "Sales invoices minus expense records; purchase bills are shown separately."
        ),
        previous_period=previous_period,
        balances_as_of=balances_as_of,
        unmatched_receivables=unmatched_receivables,
        overdue_receivables=overdue_receivables,
        unmatched_payables=unmatched_payables,
        overdue_payables=overdue_payables,
        imported_record_count=total_count,
    )


@router.get("/{organization_id}/brief", response_model=FinanceBriefResponse)
def get_finance_brief(
    organization_id: UUID,
    start_date: date,
    end_date: date,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FinanceBriefResponse:
    """Build a deterministic, evidence-linked brief for an inclusive reporting period."""

    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    dashboard = get_dashboard(organization_id, start_date, end_date, auth, db)
    findings = db.scalars(
        select(Finding)
        .where(
            Finding.organization_id == organization_id,
            Finding.status.in_(("open", "in_review", "resolved", "dismissed")),
        )
        .order_by(Finding.created_at.desc())
    ).all()
    period_findings: list[FindingResponse] = []
    action_items: list[str] = []
    for finding in findings:
        try:
            record_ids = [UUID(record_id) for record_id in finding.evidence_record_ids]
        except ValueError:
            continue
        matching_record = db.scalar(
            select(FinancialRecord.id)
            .where(
                FinancialRecord.organization_id == organization_id,
                FinancialRecord.id.in_(record_ids),
                FinancialRecord.record_date >= start_date,
                FinancialRecord.record_date <= end_date,
            )
            .limit(1)
        )
        if matching_record is None:
            continue
        response = _finding_response(finding)
        period_findings.append(response)
        if finding.status in {"open", "in_review"}:
            action_items.append(f"Review finding: {finding.title}")

    currency = dashboard.currency
    summary = (
        f"For {start_date.isoformat()} through {end_date.isoformat()}, imported sales invoices "
        f"total {currency} {dashboard.sales_invoices.amount:.2f} and expense records total "
        f"{currency} {dashboard.expenses.amount:.2f}. The indicative sales-less-expenses value "
        f"is {currency} {dashboard.indicative_profit:.2f}. It is based only on these imported "
        "record types and is not an accounting profit calculation."
    )
    if not action_items:
        action_items.append("No open evidence-linked findings were found for this period.")
    return FinanceBriefResponse(
        period_start=start_date,
        period_end=end_date,
        summary=summary,
        dashboard=dashboard,
        findings=period_findings,
        action_items=action_items,
    )


def _source_row_for_record(source: SourceFile, record: FinancialRecord) -> tuple[str | None, dict[str, str | None]]:
    raw_row: dict[str, str | None] | None = None
    source_sheet: str | None = source.source_sheet
    if source.source_format == "xlsx":
        try:
            source_sheet, raw_row = read_xlsx_source_row(source.raw_content, record.source_row_number)
        except (ValueError, StopIteration) as exc:
            raise HTTPException(status_code=404, detail="Original worksheet row not found") from exc
    else:
        reader = csv.DictReader(io.StringIO(source.raw_content.decode("utf-8-sig"), newline=""))
        for row_number, row in enumerate(reader, start=2):
            if row_number == record.source_row_number:
                raw_row = {
                    key: value
                    for key, value in row.items()
                    if key is not None and (value is None or isinstance(value, str))
                }
                break
    if raw_row is None:
        raise HTTPException(status_code=404, detail="Original source row not found")
    return source_sheet, raw_row


def _record_evidence(
    db: Session, organization_id: UUID, record_id: UUID
) -> RecordEvidenceResponse:
    record = db.scalar(
        select(FinancialRecord).where(
            FinancialRecord.organization_id == organization_id,
            FinancialRecord.id == record_id,
        )
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Financial record not found")
    source = db.scalar(
        select(SourceFile).where(
            SourceFile.organization_id == organization_id,
            SourceFile.id == record.source_file_id,
        )
    )
    if source is None:
        raise HTTPException(status_code=404, detail="Source file not found")
    source_sheet, raw_row = _source_row_for_record(source, record)
    return RecordEvidenceResponse(
        record=_record_response(record),
        source_filename=source.filename,
        source_file_sha256=source.sha256,
        source_sheet=source_sheet,
        source_row=raw_row,
    )


@router.get(
    "/{organization_id}/records/{record_id}/evidence",
    response_model=RecordEvidenceResponse,
)
def get_record_evidence(
    organization_id: UUID,
    record_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> RecordEvidenceResponse:
    """Return a normalized record and its exact original CSV row to a workspace member."""

    get_organization_membership(organization_id, auth, db)
    return _record_evidence(db, organization_id, record_id)


@router.post(
    "/{organization_id}/reconciliation/run",
    response_model=ReconciliationRunResponse,
)
def run_reconciliation(
    organization_id: UUID,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ReconciliationRunResponse:
    """Generate deterministic review suggestions and findings for imported records."""

    _, membership = get_organization_membership(organization_id, auth, db)
    require_finance_editor(membership.role)
    return reconcile_workspace(db, organization_id)


@router.get(
    "/{organization_id}/reconciliation/matches",
    response_model=list[ReconciliationMatchResponse],
)
def list_reconciliation_matches(
    organization_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[ReconciliationMatchResponse]:
    """List suggested and reviewed associations with their reasons and source records."""

    get_organization_membership(organization_id, auth, db)
    bank = aliased(FinancialRecord)
    target = aliased(FinancialRecord)
    rows = db.execute(
        select(ReconciliationMatch, bank, target)
        .join(bank, ReconciliationMatch.bank_record_id == bank.id)
        .join(target, ReconciliationMatch.matched_record_id == target.id)
        .where(ReconciliationMatch.organization_id == organization_id)
        .order_by(ReconciliationMatch.confidence.desc(), ReconciliationMatch.created_at.desc())
    ).all()
    return [
        ReconciliationMatchResponse(
            id=match.id,
            confidence=match.confidence,
            reasons=match.reasons,
            status=match.status,
            bank_record=_record_response(bank_record),
            matched_record=_record_response(matched_record),
        )
        for match, bank_record, matched_record in rows
    ]


@router.patch(
    "/{organization_id}/reconciliation/matches/{match_id}",
    response_model=ReconciliationMatchResponse,
)
def update_reconciliation_match(
    organization_id: UUID,
    match_id: UUID,
    payload: MatchStatusUpdate,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ReconciliationMatchResponse:
    """Confirm or dismiss a suggestion only after an authorized human review."""

    _, membership = get_organization_membership(organization_id, auth, db)
    require_finance_editor(membership.role)
    match = db.scalar(
        select(ReconciliationMatch).where(
            ReconciliationMatch.organization_id == organization_id,
            ReconciliationMatch.id == match_id,
        )
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Reconciliation suggestion not found")
    if payload.status == "confirmed":
        already_used = db.scalar(
            select(ReconciliationMatch.id).where(
                ReconciliationMatch.organization_id == organization_id,
                ReconciliationMatch.status == "confirmed",
                ReconciliationMatch.id != match.id,
                or_(
                    ReconciliationMatch.bank_record_id == match.bank_record_id,
                    ReconciliationMatch.matched_record_id == match.matched_record_id,
                ),
            )
        )
        if already_used is not None:
            raise HTTPException(
                status_code=409,
                detail="A confirmed match already uses one of these records",
            )
    match.status = payload.status
    db.commit()
    bank_record = db.get(FinancialRecord, match.bank_record_id)
    matched_record = db.get(FinancialRecord, match.matched_record_id)
    if bank_record is None or matched_record is None:
        raise HTTPException(status_code=404, detail="Reconciliation record not found")
    return ReconciliationMatchResponse(
        id=match.id,
        confidence=match.confidence,
        reasons=match.reasons,
        status=match.status,
        bank_record=_record_response(bank_record),
        matched_record=_record_response(matched_record),
    )


@router.get("/{organization_id}/findings", response_model=list[FindingResponse])
def list_findings(
    organization_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[FindingResponse]:
    """List deterministic review findings for a member's workspace."""

    get_organization_membership(organization_id, auth, db)
    rows = db.scalars(
        select(Finding)
        .where(Finding.organization_id == organization_id)
        .order_by(Finding.created_at.desc())
    ).all()
    return [_finding_response(row) for row in rows]


@router.get("/{organization_id}/findings/{finding_id}", response_model=FindingResponse)
def get_finding(
    organization_id: UUID,
    finding_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FindingResponse:
    """Return one finding scoped to the authenticated workspace."""

    get_organization_membership(organization_id, auth, db)
    row = db.scalar(
        select(Finding).where(
            Finding.organization_id == organization_id,
            Finding.id == finding_id,
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    return _finding_response(row)


@router.get(
    "/{organization_id}/findings/{finding_id}/evidence",
    response_model=FindingEvidenceResponse,
)
def get_finding_evidence(
    organization_id: UUID,
    finding_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FindingEvidenceResponse:
    """Return a finding and up to ten supporting source rows from the same workspace."""

    finding = get_finding(organization_id, finding_id, auth, db)
    evidence: list[RecordEvidenceResponse] = []
    for record_id in dict.fromkeys(finding.evidence_record_ids):
        if len(evidence) >= 10:
            break
        try:
            evidence.append(_record_evidence(db, organization_id, UUID(record_id)))
        except (ValueError, HTTPException):
            continue
    return FindingEvidenceResponse(finding=finding, evidence=evidence)


@router.post("/{organization_id}/ai/ask", response_model=AskFinanceResponse)
def ask_finance(
    organization_id: UUID,
    payload: AskFinanceRequest,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> AskFinanceResponse:
    """Explain trusted workspace calculations. No financial data is sent to an external model."""

    if payload.start_date and payload.end_date and payload.start_date > payload.end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    question = question_is_data(payload.question)
    if not question:
        raise HTTPException(status_code=422, detail="Enter a finance question")
    dashboard = get_dashboard(organization_id, payload.start_date, payload.end_date, auth, db)
    findings = list_findings(organization_id, auth, db)
    record_ids = db.scalars(
        select(FinancialRecord.id).where(FinancialRecord.organization_id == organization_id)
    ).all()
    context = AnalystContext(
        question=question,
        instruction_attempt=contains_instruction_attempt(question),
        dashboard=dashboard,
        findings=findings,
        trusted_facts=build_trusted_facts(dashboard),
        allowed_evidence_ids=allowed_evidence_ids(findings, list(record_ids)),
    )
    response = explain_workspace(context)
    insight = AIInsight(
        organization_id=organization_id,
        asked_by=auth.user.id,
        question=question,
        start_date=payload.start_date,
        end_date=payload.end_date,
        answer=response.model_dump(mode="json"),
        evidence_record_ids=response.evidence_ids,
    )
    db.add(insight)
    db.commit()
    db.refresh(insight)
    response.insight_id = insight.id
    return response


@router.patch("/{organization_id}/findings/{finding_id}", response_model=FindingResponse)
def update_finding_status(
    organization_id: UUID,
    finding_id: UUID,
    payload: FindingStatusUpdate,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> FindingResponse:
    """Update a finding's human review status within the authenticated workspace."""

    _, membership = get_organization_membership(organization_id, auth, db)
    require_finance_editor(membership.role)
    row = db.scalar(
        select(Finding).where(
            Finding.organization_id == organization_id,
            Finding.id == finding_id,
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    row.status = payload.status
    db.commit()
    return _finding_response(row)
