"""In-memory parsing and deterministic validation for user supplied CSV data."""

import csv
import io
import re
import zipfile
import zlib
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from finpilot.finance_schemas import SourceType
from finpilot.services.xlsx_reader import XlsxReadError, read_xlsx_table

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_CSV_ROWS = 10_000
AMOUNT_QUANTUM = Decimal("0.01")

ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "transaction_date", "txn_date", "invoice_date", "bill_date", "expense_date"),
    "due_date": ("due_date", "due"),
    "description": ("description", "narration", "details", "particulars", "item"),
    "amount": ("amount", "total", "invoice_amount", "bill_amount", "expense_amount"),
    "direction": ("direction", "debit_credit", "type"),
    "reference": (
        "reference",
        "reference_number",
        "ref",
        "invoice_number",
        "invoice_no",
        "bill_number",
    ),
    "counterparty": ("counterparty", "customer", "vendor", "payee", "party"),
    "debit": ("debit", "withdrawal", "withdrawals"),
    "credit": ("credit", "deposit", "deposits"),
}


class CsvValidationError(ValueError):
    """Raised when a file cannot be interpreted as a supported CSV dataset."""


def parse_xlsx_rows(
    raw_content: bytes, source_type: SourceType
) -> tuple[list[tuple[int, dict[str, str | None], list[dict[str, str]]]], int, str]:
    """Parse the first visible worksheet without executing formulas or macros."""

    if not raw_content:
        raise CsvValidationError("The uploaded spreadsheet is empty")
    if len(raw_content) > MAX_UPLOAD_BYTES:
        raise CsvValidationError("Files must be 5 MB or smaller")
    try:
        sheet_name, rows = read_xlsx_table(raw_content)
    except XlsxReadError as exc:
        raise CsvValidationError(str(exc)) from exc
    except (zipfile.BadZipFile, zlib.error, OSError, KeyError, ValueError, OverflowError) as exc:
        raise CsvValidationError("Could not read this .xlsx spreadsheet") from exc
    if len(rows) > MAX_CSV_ROWS + 1:
        raise CsvValidationError(f"Spreadsheets are limited to {MAX_CSV_ROWS:,} data rows")
    serialized = io.StringIO(newline="")
    writer = csv.writer(serialized)
    writer.writerows(rows)
    parsed, row_count = parse_csv_rows(serialized.getvalue().encode("utf-8"), source_type)
    return parsed, row_count, sheet_name


def read_xlsx_source_row(raw_content: bytes, row_number: int) -> tuple[str, dict[str, str | None]]:
    """Read one exact worksheet row for evidence display after membership checks."""
    try:
        sheet_name, rows = read_xlsx_table(raw_content)
    except XlsxReadError as exc:
        raise ValueError("Worksheet could not be read") from exc
    if row_number < 2 or row_number > len(rows):
        raise ValueError("Worksheet row missing")
    headers = rows[0]
    values = rows[row_number - 1]
    result: dict[str, str | None] = {}
    for index, header in enumerate(headers):
        key = header or f"column_{index + 1}"
        if key in result:
            key = f"{key} ({index + 1})"
        result[key] = values[index] if index < len(values) else None
    return sheet_name, result


def _date_value(value: str | None) -> date:
    if not value or not value.strip():
        raise ValueError("A date is required")
    cleaned = value.strip()
    for pattern in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(cleaned, pattern).date()
        except ValueError:
            continue
    raise ValueError("Use YYYY-MM-DD, DD-MM-YYYY, or DD/MM/YYYY")


def _amount_value(value: str | None) -> Decimal:
    if value is None or not value.strip():
        raise ValueError("An amount is required")
    cleaned = value.strip()
    negative_by_parentheses = cleaned.startswith("(") and cleaned.endswith(")")
    if negative_by_parentheses:
        cleaned = cleaned[1:-1].strip()
    cleaned = re.sub(r"^([+-]?)\s*(?:\u20b9|INR\s*)", r"\1", cleaned, flags=re.IGNORECASE).strip()
    integer_part = cleaned.lstrip("+-").split(".", maxsplit=1)[0]
    if "," in integer_part:
        groups = integer_part.split(",")
        if (
            not 2 <= len(groups)
            or not 1 <= len(groups[0]) <= 3
            or len(groups[-1]) != 3
            or any(len(group) not in (2, 3) for group in groups[1:-1])
            or any(not group.isdigit() for group in groups)
        ):
            raise ValueError("Use valid comma grouping, such as 1,25,000 or 125,000")
    cleaned = cleaned.replace(",", "")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError("Enter a valid amount") from exc
    if negative_by_parentheses:
        amount = -amount
    if not amount.is_finite() or amount == 0:
        raise ValueError("Amount must be non-zero")
    if abs(amount).adjusted() > 15:
        raise ValueError("Amount exceeds the supported range")
    try:
        rounded_amount = amount.quantize(AMOUNT_QUANTUM, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError("Amount exceeds the supported range") from exc
    if rounded_amount != amount:
        raise ValueError("Amount cannot have more than two decimal places")
    return rounded_amount


def _direction_value(value: str | None) -> str:
    normalized = (value or "").strip().casefold()
    if normalized in {"credit", "cr", "deposit", "in", "inflow"}:
        return "credit"
    if normalized in {"debit", "dr", "withdrawal", "out", "outflow"}:
        return "debit"
    raise ValueError("Use credit/deposit/inflow or debit/withdrawal/outflow")


def parse_csv_rows(
    raw_content: bytes, source_type: SourceType
) -> tuple[list[tuple[int, dict[str, str | None], list[dict[str, str]]]], int]:
    """Parse CSV rows to canonical text values and row-level validation issues."""

    if not raw_content:
        raise CsvValidationError("The uploaded CSV is empty")
    if len(raw_content) > MAX_UPLOAD_BYTES:
        raise CsvValidationError("CSV files must be 5 MB or smaller")
    try:
        content = raw_content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvValidationError("Save the CSV as UTF-8 and upload it again") from exc

    reader = csv.DictReader(io.StringIO(content, newline=""))
    if not reader.fieldnames:
        raise CsvValidationError("The CSV must contain a header row")
    headers = [
        re.sub(r"[^a-z0-9]+", "_", item.strip().casefold()).strip("_") for item in reader.fieldnames
    ]
    if not any(headers):
        raise CsvValidationError("The CSV header row is empty")
    if len(headers) != len(set(headers)):
        raise CsvValidationError("The CSV contains duplicate column names")
    reader.fieldnames = headers

    columns: dict[str, str] = {}
    for canonical, aliases in ALIASES.items():
        match = next((alias for alias in aliases if alias in headers), None)
        if match is not None:
            columns[canonical] = match
    missing = [field for field in ("date", "description") if field not in columns]
    if "amount" not in columns and not (
        source_type == SourceType.BANK_TRANSACTION and {"debit", "credit"} & columns.keys()
    ):
        missing.append("amount")
    if missing:
        raise CsvValidationError(
            "Missing required columns: "
            + ", ".join(missing)
            + ". Supported headers are listed in the import template."
        )
    if (
        source_type == SourceType.BANK_TRANSACTION
        and "direction" not in columns
        and not ("debit" in columns or "credit" in columns)
    ):
        raise CsvValidationError(
            "Bank transaction CSVs require a direction column or debit/credit columns"
        )

    parsed: list[tuple[int, dict[str, str | None], list[dict[str, str]]]] = []
    for row_number, source_row in enumerate(reader, start=2):
        if row_number - 1 > MAX_CSV_ROWS:
            raise CsvValidationError(f"CSV files are limited to {MAX_CSV_ROWS:,} data rows")
        row = {key: value for key, value in (source_row or {}).items() if key is not None}
        errors: list[dict[str, str]] = []
        if source_row is not None and None in source_row:
            errors.append(
                {"field": "columns", "message": "This row has more values than the header"}
            )
        values: dict[str, str | None] = {
            "date": None,
            "due_date": None,
            "description": None,
            "amount": None,
            "direction": None,
            "reference": None,
            "counterparty": None,
        }

        def cell(field: str, row: dict[str, str | None] = row) -> str | None:
            column = columns.get(field)
            value = row.get(column) if column is not None else None
            return value.strip() if isinstance(value, str) and value.strip() else None

        try:
            values["date"] = _date_value(cell("date")).isoformat()
        except ValueError as exc:
            errors.append({"field": "date", "message": str(exc)})

        description = cell("description")
        if description is None:
            errors.append({"field": "description", "message": "A description is required"})
        elif len(description) > 500:
            errors.append(
                {"field": "description", "message": "Description must be 500 characters or fewer"}
            )
        else:
            values["description"] = description

        amount_source = cell("amount")
        direction: str | None = None
        amount_from_split_columns = False
        if source_type == SourceType.BANK_TRANSACTION and (
            "debit" in columns or "credit" in columns
        ):
            debit_value = cell("debit")
            credit_value = cell("credit")
            if debit_value and credit_value:
                errors.append(
                    {"field": "amount", "message": "Fill either debit or credit, not both"}
                )
            elif debit_value or credit_value:
                amount_source = debit_value or credit_value
                direction = "debit" if debit_value else "credit"
                amount_from_split_columns = True
        try:
            amount = _amount_value(amount_source)
            if source_type == SourceType.BANK_TRANSACTION and amount_from_split_columns:
                amount = abs(amount)
            elif source_type == SourceType.BANK_TRANSACTION and amount < 0:
                explicit_direction = cell("direction")
                if explicit_direction and _direction_value(explicit_direction) != "debit":
                    raise ValueError("A negative bank amount must have debit direction")
                direction = "debit"
                amount = abs(amount)
            values["amount"] = format(amount, ".2f")
        except ValueError as exc:
            errors.append({"field": "amount", "message": str(exc)})

        if source_type == SourceType.BANK_TRANSACTION:
            try:
                direction = direction or _direction_value(cell("direction"))
                values["direction"] = direction
            except ValueError as exc:
                errors.append({"field": "direction", "message": str(exc)})
        else:
            values["direction"] = None

        due_date = cell("due_date")
        if due_date:
            try:
                values["due_date"] = _date_value(due_date).isoformat()
            except ValueError:
                errors.append({"field": "due_date", "message": "Enter a valid due date"})
        for field in ("reference", "counterparty"):
            value = cell(field)
            limit = 150 if field == "reference" else 200
            if value is not None and len(value) > limit:
                errors.append(
                    {
                        "field": field,
                        "message": f"{field.title()} must be {limit} characters or fewer",
                    }
                )
            else:
                values[field] = value
        if not any(value is not None for value in values.values()):
            continue
        parsed.append((row_number, values, errors))
    if not parsed:
        raise CsvValidationError("The CSV contains no data rows")
    return parsed, len(parsed)
