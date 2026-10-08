# Finance Domain Skill

## Purpose

Understand the FinPilot finance domain before implementing financial functionality.

## Core entities

- Customer
- Vendor
- Invoice
- Bill
- Payment
- Bank transaction
- Expense
- Account
- Financial period
- Finding
- Reconciliation

## Important principles

FinPilot is an intelligence layer.

It does not replace the accounting ledger in MVP.

Financial calculations must be deterministic.

AI explanations must reference evidence.

## Financial concepts

### Revenue

Revenue represents recognized sales records available in the imported dataset.

Do not infer accounting recognition rules that are not explicitly represented in the available data.

### Receivable

Outstanding customer invoice amount.

### Payable

Outstanding vendor bill amount.

### Overdue

Outstanding amount where the due date has passed.

### Reconciliation

The process of associating financial records across sources.

Example:

Bank payment → Invoice

## Important distinction

Never assume:

```text
invoice = payment
```

An invoice can be:

- unpaid
- partially paid
- fully paid
- overpaid

## AI behavior

AI must distinguish:

FACT

from

INFERENCE

from

RECOMMENDATION.

Example:

FACT:
"Invoice INV-102 is ₹100,000."

INFERENCE:
"The payment appears to correspond to this invoice."

RECOMMENDATION:
"Review the payment before marking it reconciled."

Never present inference as fact.