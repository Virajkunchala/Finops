# FinPilot sample import data

These small UTF-8 CSV files are synthetic examples for trying the workspace import and reconciliation screens. They contain no real customer or bank data. Set the workspace currency to INR before importing.

## Suggested order

1. Import `sales_invoices.csv` as **Sales invoices**.
2. Import `purchase_bills.csv` as **Purchase bills**.
3. Import `expenses.csv` as **Expenses**.
4. Import `bank_transactions.csv` as **Bank transactions**.
5. Run reconciliation and review the suggested matches. Suggestions are not confirmed until you confirm them in the UI.

The bank credit `INV-1001` shares the date, amount, reference, and counterparty with sales invoice `INV-1001`. Bank debit `BILL-2001` shares its date, amount, and reference with purchase bill `BILL-2001`. The `OFFICE-EXP-01` bank debit matches an expense by date, amount, and reference. Other rows intentionally have no exact counterpart and should remain unmatched/findings.

`invalid_rows.csv` is an optional bank transaction file for checking row validation. It contains one valid row and one row with an invalid date and direction. The preview should show the row-level errors; only the valid row can be imported.

Use each file only once per workspace: the API rejects duplicate file contents in the same workspace. To repeat the exercise, use a fresh workspace or make a harmless change to a copy of the CSV.
