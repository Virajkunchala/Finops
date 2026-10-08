"use client";

import { useState } from "react";

import { EvidenceDialog } from "@/components/evidence/EvidenceDialog";
import { useWorkspace } from "@/components/workspace/WorkspaceShell";
import { API } from "@/lib/api";
import type { Evidence, FinanceBrief } from "@/lib/types";

export default function BriefPage() {
  const { organizationId, periodStart, periodEnd, setMessage, busy, setBusy } = useWorkspace();
  const [brief, setBrief] = useState<FinanceBrief | null>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);

  async function generateBrief() {
    if (!periodStart || !periodEnd) {
      setMessage("Choose both dates on the dashboard before generating a finance brief.");
      return;
    }
    setBusy(true);
    try {
      const params = new URLSearchParams({ start_date: periodStart, end_date: periodEnd });
      const response = await fetch(`${API}/api/v1/organizations/${organizationId}/brief?${params}`, {
        credentials: "include",
      });
      const payload = (await response.json()) as FinanceBrief & { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Could not generate the finance brief.");
      setBrief(payload);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
    } finally {
      setBusy(false);
    }
  }

  async function viewEvidence(recordIds: string[]) {
    const uniqueIds = [...new Set(recordIds)].slice(0, 10);
    const responses = await Promise.all(
      uniqueIds.map((recordId) =>
        fetch(`${API}/api/v1/organizations/${organizationId}/records/${recordId}/evidence`, {
          credentials: "include",
        }),
      ),
    );
    const payloads = await Promise.all(
      responses.map(async (response) => {
        const payload = (await response.json()) as Evidence & { detail?: string };
        if (!response.ok) throw new Error(payload.detail ?? "Could not load evidence.");
        return payload;
      }),
    );
    setEvidence(payloads);
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm" id="finance-brief">
      <h2 className="text-xl font-semibold">Monthly finance brief</h2>
      <p className="mt-2 text-sm text-slate-500">
        This page is a deterministic summary of imported totals and open findings. It is not accounting or tax advice.
      </p>
      <button
        className="mt-4 rounded-lg border border-emerald-900 px-4 py-2 text-sm font-medium text-emerald-900"
        disabled={busy}
        onClick={() => void generateBrief()}
      >
        Generate finance brief
      </button>
      {brief ? (
        <div className="mt-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <h3 className="text-lg font-semibold">
              {brief.period_start} to {brief.period_end}
            </h3>
            <button className="rounded-lg border border-slate-300 px-4 py-2 text-sm print:hidden" onClick={() => window.print()}>
              Print
            </button>
          </div>
          <p className="mt-3 max-w-4xl text-sm leading-6 text-slate-700">{brief.summary}</p>
          <h4 className="mt-5 font-semibold">Recommended actions</h4>
          <ul className="mt-2 list-disc space-y-2 pl-5 text-sm">
            {brief.action_items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          {brief.findings.length > 0 ? (
            <ul className="mt-4 space-y-2">
              {brief.findings.map((finding) => (
                <li className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-amber-50 p-3 text-sm" key={finding.id}>
                  <span>
                    {finding.title} · {finding.status.replaceAll("_", " ")}
                  </span>
                  <button
                    className="text-emerald-900 underline print:hidden"
                    onClick={() => void viewEvidence(finding.evidence_record_ids)}
                  >
                    View evidence ({finding.evidence_record_ids.length})
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
      <EvidenceDialog evidence={evidence} onClose={() => setEvidence([])} />
    </section>
  );
}
