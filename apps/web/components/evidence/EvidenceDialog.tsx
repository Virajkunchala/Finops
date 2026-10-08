"use client";

import { formatMoney } from "@/lib/format";
import type { Evidence } from "@/lib/types";

export function EvidenceDialog({
  evidence,
  onClose,
}: {
  evidence: Evidence[];
  onClose: () => void;
}) {
  if (evidence.length === 0) return null;
  return (
    <div
      className="fixed inset-0 z-10 grid place-items-center bg-slate-950/40 p-4"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        aria-labelledby="evidence-title"
        aria-modal="true"
        className="max-h-[85vh] w-full max-w-3xl overflow-auto rounded-2xl bg-white p-6 shadow-xl"
        role="dialog"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold" id="evidence-title">
              Supporting source evidence
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Showing up to 10 source records. Each row is the original uploaded file, not an AI
              invention.
            </p>
          </div>
          <button className="rounded-md border border-slate-300 px-3 py-1 text-sm" onClick={onClose}>
            Close
          </button>
        </div>
        <div className="mt-4 space-y-4">
          {evidence.map((item) => (
            <article className="rounded-xl border border-slate-200 p-4" key={item.record.id}>
              <h3 className="break-all font-medium">
                {item.source_filename}
                {item.source_sheet ? ` · ${item.source_sheet}` : ""} · row {item.record.source_row_number}
              </h3>
              <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-xs text-slate-500">Normalized date</dt>
                  <dd>{item.record.record_date}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Normalized amount</dt>
                  <dd>{formatMoney(item.record.amount, item.record.currency)}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Normalized description</dt>
                  <dd>{item.record.description}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Source file SHA-256</dt>
                  <dd className="break-all text-xs">{item.source_file_sha256}</dd>
                </div>
              </dl>
              <h4 className="mt-4 text-sm font-medium">Original {item.source_sheet ? "worksheet" : "CSV"} row</h4>
              <pre className="mt-2 overflow-auto rounded-lg bg-slate-50 p-4 text-xs">
                {JSON.stringify(item.source_row, null, 2)}
              </pre>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}
