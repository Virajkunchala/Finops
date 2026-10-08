# Financial Data Ingestion Skill

## Purpose

Build reliable ingestion pipelines for financial files.

## Pipeline

```text
Upload
 ↓
File validation
 ↓
Parsing
 ↓
Schema detection
 ↓
Column mapping
 ↓
Normalization
 ↓
Validation
 ↓
Persistence
```

## Requirements

Never directly insert raw uploaded values into production financial tables without validation.

Store:

- source file
- source row
- normalized entity
- validation status

## CSV/XLSX

Support:

- UTF-8
- common date formats
- INR amounts
- commas in amounts
- negative amounts
- debit/credit columns
- missing values

## Amount parsing

Handle:

```text
₹1,25,000
1,25,000
125000
125,000.00
-125000
```

Use Decimal.

## Error handling

Do not fail the entire import because of one malformed row unless the error makes the dataset unusable.

Produce row-level validation errors.

Example:

```json
{
  "row": 42,
  "field": "amount",
  "error": "Invalid amount"
}
```

## Traceability

Every normalized record must retain:

- source_file_id
- source_row_number
- source_type

Never discard source lineage.