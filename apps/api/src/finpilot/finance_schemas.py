"""Typed contracts for workspace finance imports and summaries."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class SourceType(StrEnum):
    BANK_TRANSACTION = "bank_transaction"
    SALES_INVOICE = "sales_invoice"
    PURCHASE_BILL = "purchase_bill"
    EXPENSE = "expense"


class SourceFormat(StrEnum):
    CSV = "csv"
    XLSX = "xlsx"


class ValidationIssue(BaseModel):
    row_number: int
    field: str
    message: str


class ImportValidationResponse(BaseModel):
    source_file_id: UUID
    filename: str
    source_format: SourceFormat
    source_sheet: str | None
    source_type: SourceType
    status: str
    row_count: int
    valid_row_count: int
    invalid_row_count: int
    issues: list[ValidationIssue]


class SourceFileResponse(BaseModel):
    id: UUID
    filename: str
    source_format: SourceFormat
    source_sheet: str | None
    source_type: SourceType
    status: str
    row_count: int
    valid_row_count: int
    created_at: datetime


class FinancialRecordResponse(BaseModel):
    id: UUID
    source_file_id: UUID
    source_row_number: int
    record_type: SourceType
    record_date: date
    due_date: date | None
    description: str
    reference: str | None
    counterparty: str | None
    amount: Decimal
    currency: str
    direction: str | None


class MetricResponse(BaseModel):
    amount: Decimal
    currency: str
    record_count: int


class PeriodComparisonResponse(BaseModel):
    previous_start_date: date
    previous_end_date: date
    sales_invoices: MetricResponse
    expenses: MetricResponse
    indicative_profit: Decimal
    sales_change_amount: Decimal
    sales_change_percent: Decimal | None
    expenses_change_amount: Decimal
    expenses_change_percent: Decimal | None
    indicative_profit_change_amount: Decimal
    indicative_profit_change_percent: Decimal | None


class DashboardResponse(BaseModel):
    organization_id: UUID
    organization_name: str
    currency: str
    first_record_date: date | None
    last_record_date: date | None
    sales_invoices: MetricResponse
    expenses: MetricResponse
    purchase_bills: MetricResponse
    bank_inflows: MetricResponse
    bank_outflows: MetricResponse
    bank_net_movement: Decimal
    indicative_profit: Decimal
    indicative_profit_basis: str
    previous_period: PeriodComparisonResponse | None
    balances_as_of: date
    unmatched_receivables: MetricResponse
    overdue_receivables: MetricResponse
    unmatched_payables: MetricResponse
    overdue_payables: MetricResponse
    imported_record_count: int


class ImportProcessResponse(BaseModel):
    source_file_id: UUID
    imported_record_count: int
    skipped_invalid_rows: int
    status: str


class MatchStatusUpdate(BaseModel):
    status: Literal["confirmed", "dismissed"]


class ReconciliationRunResponse(BaseModel):
    suggested_match_count: int
    unmatched_bank_transaction_count: int
    duplicate_candidate_count: int


class ReconciliationMatchResponse(BaseModel):
    id: UUID
    confidence: Decimal
    reasons: list[str]
    status: str
    bank_record: FinancialRecordResponse
    matched_record: FinancialRecordResponse


class FindingResponse(BaseModel):
    id: UUID
    finding_type: str
    severity: str
    title: str
    description: str
    amount: Decimal | None
    currency: str | None
    evidence_record_ids: list[str]
    status: str
    created_at: datetime


class FinanceBriefResponse(BaseModel):
    period_start: date
    period_end: date
    summary: str
    dashboard: DashboardResponse
    findings: list[FindingResponse]
    action_items: list[str]


class FindingStatusUpdate(BaseModel):
    status: Literal["open", "in_review", "resolved", "dismissed"]


class RecordEvidenceResponse(BaseModel):
    record: FinancialRecordResponse
    source_filename: str
    source_file_sha256: str
    source_sheet: str | None
    source_row: dict[str, str | None]


class FindingEvidenceResponse(BaseModel):
    finding: FindingResponse
    evidence: list[RecordEvidenceResponse]


class AskFinanceRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    start_date: date | None = None
    end_date: date | None = None


class AnalystStatement(BaseModel):
    kind: Literal["FACT", "INFERENCE", "RECOMMENDATION"]
    text: str
    evidence_ids: list[str]


class AskFinanceResponse(BaseModel):
    answer: str
    statements: list[AnalystStatement]
    key_findings: list[str]
    possible_causes: list[str]
    recommendations: list[str]
    evidence_ids: list[str]
    confidence: float
    analysis_method: Literal["deterministic"]
    data_sent_externally: bool
    insight_id: UUID | None = None
