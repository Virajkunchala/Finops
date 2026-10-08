export const SOURCE_TYPES = [
  ["bank_transaction", "Bank transactions"],
  ["sales_invoice", "Sales invoices"],
  ["purchase_bill", "Purchase bills"],
  ["expense", "Expenses"],
] as const;

export type SourceType = (typeof SOURCE_TYPES)[number][0];

export type Org = {
  id: string;
  name: string;
  industry: string | null;
  financial_year_start_month: number;
  currency: string;
  gstin: string | null;
};

export type Auth = {
  csrf_token: string;
  user: { id: string; email: string };
  memberships: { organization: Org; role: string }[];
};

export type Metric = { amount: string; currency: string; record_count: number };

export type Comparison = {
  previous_start_date: string;
  previous_end_date: string;
  indicative_profit: string;
  sales_change_amount: string;
  sales_change_percent: string | null;
  expenses_change_amount: string;
  expenses_change_percent: string | null;
  indicative_profit_change_amount: string;
  indicative_profit_change_percent: string | null;
};

export type Dashboard = {
  currency: string;
  first_record_date: string | null;
  last_record_date: string | null;
  imported_record_count: number;
  bank_net_movement: string;
  indicative_profit: string;
  indicative_profit_basis: string;
  balances_as_of: string;
  unmatched_receivables: Metric;
  overdue_receivables: Metric;
  unmatched_payables: Metric;
  overdue_payables: Metric;
  previous_period: Comparison | null;
  sales_invoices: Metric;
  expenses: Metric;
  purchase_bills: Metric;
  bank_inflows: Metric;
  bank_outflows: Metric;
};

export type RecordRow = {
  id: string;
  source_file_id: string;
  source_row_number: number;
  record_type: string;
  record_date: string;
  description: string;
  reference: string | null;
  counterparty: string | null;
  amount: string;
  currency: string;
  direction: string | null;
};

export type FileRow = {
  id: string;
  filename: string;
  source_format: "csv" | "xlsx";
  source_sheet: string | null;
  source_type: string;
  status: string;
  row_count: number;
  valid_row_count: number;
};

export type Preview = {
  source_file_id: string;
  filename: string;
  source_format: "csv" | "xlsx";
  source_sheet: string | null;
  row_count: number;
  valid_row_count: number;
  invalid_row_count: number;
  issues: { row_number: number; field: string; message: string }[];
};

export type ReconciliationMatch = {
  id: string;
  confidence: number;
  reasons: string[];
  status: string;
  bank_record: RecordRow;
  matched_record: RecordRow;
};

export type Finding = {
  id: string;
  finding_type: string;
  severity: string;
  title: string;
  description: string;
  amount: string | null;
  currency: string | null;
  evidence_record_ids: string[];
  status: string;
};

export type FinanceBrief = {
  period_start: string;
  period_end: string;
  summary: string;
  findings: Finding[];
  action_items: string[];
};

export type Evidence = {
  record: RecordRow;
  source_filename: string;
  source_file_sha256: string;
  source_sheet: string | null;
  source_row: Record<string, string | null>;
};

export type AnalystStatement = {
  kind: "FACT" | "INFERENCE" | "RECOMMENDATION";
  text: string;
  evidence_ids: string[];
};

export type AskFinanceAnswer = {
  answer: string;
  statements: AnalystStatement[];
  key_findings: string[];
  possible_causes: string[];
  recommendations: string[];
  evidence_ids: string[];
  confidence: number;
  analysis_method: "deterministic";
  data_sent_externally: boolean;
  insight_id: string | null;
};
