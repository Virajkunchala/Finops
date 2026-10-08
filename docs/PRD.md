# FinPilot AI
## AI Finance Operations for Indian SMEs

**Version:** 1.0  
**Product:** FinPilot AI  
**Phase:** MVP / Phase 1

---

# 1. Product Vision

FinPilot AI is an AI-native finance operations platform for Indian SMEs.

The MVP helps businesses understand their financial position by ingesting financial data, normalizing it, reconciling transactions, identifying anomalies and exceptions, explaining financial changes, and generating an actionable monthly finance review.

FinPilot is not an accounting-system replacement.

The MVP should operate as an intelligence and analysis layer on top of existing financial data.

---

# 2. MVP Goal

The MVP must answer one primary question:

> "What needs my attention in my business finances?"

The system should allow a business owner or finance user to upload financial data and receive:

1. Financial summary
2. Reconciliation status
3. Exceptions
4. Anomalies
5. Receivables/payables observations
6. Month-over-month changes
7. AI-generated explanations
8. Evidence supporting every important AI conclusion
9. Actionable recommendations
10. Monthly finance briefing

---

# 3. Target Customer

Initial target:

Indian SMEs with:

- 10–100 employees
- GST registration
- Existing accounting process
- Tally, Zoho Books, Excel or similar systems
- Accountant or finance staff
- Business owner who wants better financial visibility

Initial industries:

- IT/services
- agencies
- distributors
- professional services
- small manufacturers
- contractors

Do not optimize the MVP for large enterprises.

---

# 4. MVP Data Sources

The MVP must support file-based ingestion.

Supported inputs:

- CSV
- XLSX
- PDF where practical
- Bank statement exports
- Sales invoice exports
- Purchase bill exports
- Expense exports

The system must not require direct bank/GST/Tally integration for MVP.

Integration architecture should be designed so these can be added later.

---

# 5. Core User Journey

## Step 1 — Sign up

User creates:

- Organization
- User account
- Organization profile

---

## Step 2 — Create finance workspace

User enters:

- Business name
- Industry
- Financial year
- Currency
- Optional GSTIN

---

## Step 3 — Upload data

User uploads one or more files.

Example:

- bank_statement.xlsx
- sales_invoices.xlsx
- purchase_bills.xlsx
- expenses.xlsx

---

## Step 4 — Data validation

System validates:

- file format
- required columns
- dates
- amounts
- duplicate rows
- missing values
- invalid records

The system must show validation errors before processing.

---

## Step 5 — Normalize

Raw source data is converted into canonical financial records.

Never allow AI-generated records to silently overwrite source data.

Every normalized record must retain source traceability.

---

## Step 6 — Reconciliation

System attempts:

- bank ↔ invoice matching
- bank ↔ expense matching
- invoice ↔ payment matching
- duplicate detection

Each match must contain:

- match status
- confidence
- matching reason
- source records

---

## Step 7 — Financial analysis

System calculates:

- revenue
- expenses
- profit
- cash position
- receivables
- payables
- overdue amounts
- transaction counts
- month-over-month changes

---

## Step 8 — AI investigation

AI analyzes deterministic financial results.

AI may:

- explain changes
- identify likely causes
- summarize exceptions
- prioritize issues
- answer financial questions

AI must not invent financial facts.

---

## Step 9 — Findings

System produces findings classified as:

- Critical
- High
- Medium
- Low
- Informational

Each finding must contain supporting evidence.

---

## Step 10 — Finance briefing

Generate a monthly finance briefing containing:

- executive summary
- revenue
- expenses
- profit
- cash
- receivables
- payables
- major changes
- critical issues
- recommendations

---

# 6. MVP Features

## 6.1 Authentication

Required:

- Sign up
- Login
- Logout
- Password reset
- Session management

Roles:

- Owner
- Admin
- Finance user
- Viewer

---

# 7. Organization Management

Each user belongs to an organization.

All financial data must be isolated by organization.

Required:

- Create organization
- Update organization
- Invite user
- Change user role
- Remove user

---

# 8. File Upload

Required:

- Drag-and-drop upload
- File type validation
- File size validation
- Upload progress
- Upload history
- Processing status

Processing states:

```text
UPLOADED
VALIDATING
VALIDATION_FAILED
NORMALIZING
NORMALIZED
ANALYZING
COMPLETED
FAILED
```

---

# 9. Financial Data Model

Canonical entities:

- Transaction
- Customer
- Vendor
- Invoice
- Bill
- Expense
- Payment
- Bank account
- Financial period

Every canonical record should include:

- organization_id
- source_file_id
- source_row_reference
- created_at
- updated_at

---

# 10. Dashboard

Dashboard must show:

## Financial summary

- Revenue
- Expenses
- Profit
- Cash
- Receivables
- Payables

## Attention summary

Example:

```text
3 Critical
7 Need Review
7 Observations
```

## Findings

Display:

- severity
- title
- amount
- explanation
- status

## Trends

Show month-over-month changes.

Avoid unnecessary charts.

The dashboard should prioritize decisions and exceptions over visual decoration.

---

# 11. Reconciliation Engine

Reconciliation must be deterministic wherever possible.

Matching factors can include:

- amount
- transaction date
- invoice date
- reference number
- customer/vendor
- payment description
- invoice number

Possible statuses:

```text
MATCHED
PARTIAL_MATCH
UNMATCHED
DUPLICATE
SUSPICIOUS
MANUAL_REVIEW
```

Every automatic match must store:

- confidence score
- matching rules
- source IDs

AI must not be the sole authority for financial matching.

---

# 12. Duplicate Detection

Detect likely duplicate:

- bank transactions
- invoices
- bills
- expenses

Duplicate detection should use deterministic and fuzzy matching where appropriate.

Possible duplicate signals:

- same amount
- same date
- same reference
- same vendor
- same invoice number
- similar description

Duplicates must be presented as candidates, not automatically deleted.

---

# 13. Financial Metrics

All core financial metrics must be calculated by application code.

Do not ask an LLM to calculate financial totals.

Required metrics:

### Revenue

Sum of valid sales invoices for the selected period.

### Expenses

Sum of valid expense records.

### Profit

Revenue minus expenses.

### Receivables

Outstanding customer invoice amounts.

### Payables

Outstanding vendor bill amounts.

### Overdue receivables

Invoices whose due date has passed and remain unpaid.

### Month-over-month variance

```text
current_period - previous_period
```

and

```text
(current_period - previous_period) / previous_period
```

Handle zero and negative denominators safely.

---

# 14. AI Finance Analyst

The AI layer receives structured financial information rather than raw uncontrolled documents whenever possible.

Input:

- financial metrics
- findings
- transaction evidence
- reconciliation results
- historical comparisons

Output:

- explanation
- likely causes
- observations
- recommendations
- confidence
- evidence references

AI output must use structured JSON internally.

---

# 15. AI Ask Finance

Users can ask questions such as:

- Why did profit decrease?
- Which customers have overdue payments?
- Which expenses increased?
- What changed this month?
- Which vendor expenses are unusual?
- Why is cash lower despite higher revenue?

The system should:

1. Interpret the question.
2. Identify required financial data.
3. Query deterministic data.
4. Calculate required metrics.
5. Retrieve supporting evidence.
6. Generate explanation.
7. Return evidence references.

---

# 16. Evidence Requirement

Every material AI financial claim must be traceable.

Example:

AI:

> Expenses increased by ₹4.8L.

The response must be backed by:

- previous period total
- current period total
- contributing categories
- relevant transaction IDs

Users must be able to click "View evidence".

No unsupported financial claims.

---

# 17. Findings Engine

Finding structure:

```json
{
  "type": "UNMATCHED_TRANSACTION",
  "severity": "HIGH",
  "title": "₹2.4L unmatched bank transactions",
  "description": "...",
  "amount": 240000,
  "confidence": 0.94,
  "evidence_ids": [],
  "status": "OPEN"
}
```

Finding statuses:

```text
OPEN
IN_REVIEW
RESOLVED
DISMISSED
```

---

# 18. Finance Brief

Monthly report sections:

1. Executive summary
2. Revenue
3. Expenses
4. Profit
5. Cash
6. Receivables
7. Payables
8. Reconciliation
9. Critical findings
10. Significant changes
11. AI observations
12. Recommended actions

---

# 19. Audit Trail

The system must log:

- user actions
- data imports
- reconciliation decisions
- finding changes
- AI analysis requests
- report generation
- approval/resolution actions

Financial source records must never be silently mutated.

---

# 20. AI Safety Rules

The AI must:

- never fabricate transactions
- never fabricate financial amounts
- never fabricate invoices
- never fabricate GST information
- never claim a transaction exists without evidence
- never silently modify source financial data
- never execute financial transactions
- never make irreversible financial changes
- clearly distinguish fact from inference
- provide evidence for material conclusions

Use language such as:

"Based on the available records..."

when evidence is incomplete.

---

# 21. Out of Scope

Do not build in MVP:

- GST filing
- payment execution
- payroll
- lending
- credit scoring
- inventory management
- invoice generation
- full accounting ledger
- bank APIs
- direct GST APIs
- Tally integration
- Zoho integration
- mobile application
- autonomous financial transactions

These are future capabilities.

---

# 22. Definition of Done

A feature is complete only when:

1. Backend implementation exists.
2. Frontend implementation exists where applicable.
3. Database migration exists.
4. Unit tests exist.
5. Integration tests exist where applicable.
6. API validation exists.
7. Error handling exists.
8. Authentication/authorization is enforced.
9. Organization-level data isolation is verified.
10. Logging exists for important actions.
11. Documentation is updated.
12. No known critical security issue remains.

---

# 23. MVP Success Criteria

A business should be able to:

1. Create an organization.
2. Upload financial files.
3. Validate files.
4. Normalize financial records.
5. View financial metrics.
6. Run reconciliation.
7. See exceptions.
8. Investigate findings.
9. Ask finance questions.
10. See evidence behind AI answers.
11. Generate a monthly finance briefing.
12. Resolve findings.

The MVP should work end-to-end without requiring any external accounting integration.