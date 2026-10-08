import Link from "next/link";

import { SeverityBadge } from "@/components/findings/SeverityBadge";
import { formatMoney } from "@/lib/format";
import type { Finding } from "@/lib/types";

export function FindingCard({
  organizationId,
  finding,
}: {
  organizationId: string;
  finding: Finding;
}) {
  return (
    <li className="rounded-xl border border-amber-200 bg-amber-50 p-4">
      <div className="flex items-center justify-between gap-3">
        <p className="font-medium">{finding.title}</p>
        <div className="flex items-center gap-2">
          <SeverityBadge severity={finding.severity} />
          <span className="text-xs capitalize">{finding.status.replaceAll("_", " ")}</span>
        </div>
      </div>
      <p className="mt-2 text-sm text-slate-700">{finding.description}</p>
      {finding.amount !== null && finding.currency ? (
        <p className="mt-2 text-sm font-medium">{formatMoney(finding.amount, finding.currency)}</p>
      ) : null}
      <Link
        className="mt-3 inline-block text-xs font-medium text-emerald-900 underline"
        href={`/workspaces/${organizationId}/findings/${finding.id}`}
      >
        Open finding and evidence
      </Link>
    </li>
  );
}
