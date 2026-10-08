import { formatMoney } from "@/lib/format";
import type { Metric } from "@/lib/types";

export function MetricCard({
  label,
  metric,
  currency,
  note,
}: {
  label: string;
  metric: Metric;
  currency: string;
  note?: string;
}) {
  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-2 text-xl font-semibold">{formatMoney(metric.amount, currency)}</p>
      <p className="mt-1 text-xs text-slate-500">{metric.record_count} source rows</p>
      {note ? <p className="mt-2 text-xs text-slate-500">{note}</p> : null}
    </article>
  );
}
