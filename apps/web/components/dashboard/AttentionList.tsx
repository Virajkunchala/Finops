import Link from "next/link";

import { formatMoney } from "@/lib/format";
import type { Dashboard, Finding } from "@/lib/types";

function tone(severity: string) {
  if (severity === "critical" || severity === "high") return "bg-red-50 border-red-200";
  if (severity === "medium") return "bg-orange-50 border-orange-200";
  return "bg-amber-50 border-amber-200";
}

export function AttentionList({
  organizationId,
  dashboard,
  findings,
}: {
  organizationId: string;
  dashboard: Dashboard;
  findings: Finding[];
}) {
  const openFindings = findings.filter((finding) => finding.status === "open" || finding.status === "in_review");
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold">What needs your attention?</h2>
      <p className="mt-1 text-sm text-slate-500">
        Indicative unmatched invoices as of {dashboard.balances_as_of}:{" "}
        {formatMoney(dashboard.overdue_receivables.amount, dashboard.currency)} past due.
      </p>
      {openFindings.length === 0 ? (
        <p className="mt-4 text-sm text-slate-500">
          No open findings. Import data and run reconciliation if you have not already.
        </p>
      ) : (
        <ul className="mt-4 space-y-3">
          {openFindings.map((finding) => (
            <li className={`rounded-xl border p-4 ${tone(finding.severity)}`} key={finding.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-medium">{finding.title}</p>
                  <p className="mt-1 text-sm text-slate-700">{finding.description}</p>
                  {finding.amount && finding.currency ? (
                    <p className="mt-2 text-sm font-medium">{formatMoney(finding.amount, finding.currency)}</p>
                  ) : null}
                </div>
                <Link
                  className="text-sm font-medium text-emerald-900 underline"
                  href={`/workspaces/${organizationId}/findings/${finding.id}`}
                >
                  Review
                </Link>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
