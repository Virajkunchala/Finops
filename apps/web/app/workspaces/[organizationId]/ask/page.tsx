"use client";

import { FormEvent, useState } from "react";

import { EvidenceDialog } from "@/components/evidence/EvidenceDialog";
import { useWorkspace } from "@/components/workspace/WorkspaceShell";
import { API } from "@/lib/api";
import type { AskFinanceAnswer, Evidence } from "@/lib/types";

export default function AskFinancePage() {
  const { organizationId, auth, periodStart, periodEnd, setMessage, busy, setBusy } = useWorkspace();
  const [question, setQuestion] = useState("What needs my attention?");
  const [answer, setAnswer] = useState<AskFinanceAnswer | null>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setAnswer(null);
    try {
      const response = await fetch(`${API}/api/v1/organizations/${organizationId}/ai/ask`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": auth.csrf_token },
        body: JSON.stringify({
          question,
          start_date: periodStart || null,
          end_date: periodEnd || null,
        }),
      });
      const payload = (await response.json()) as AskFinanceAnswer & { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Could not answer.");
      setAnswer(payload);
      setMessage(
        payload.data_sent_externally
          ? "This answer used an external model."
          : "Answered from workspace calculations. No financial data left this server.",
      );
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
    } finally {
      setBusy(false);
    }
  }

  async function showEvidence(recordIds: string[]) {
    const uniqueIds = [...new Set(recordIds)].slice(0, 10);
    if (uniqueIds.length === 0) {
      setMessage("No supporting source rows are available.");
      return;
    }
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
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold">Ask Finance</h2>
      <p className="mt-2 text-sm text-slate-500">
        FinPilot first calculates totals in PostgreSQL, then explains those facts. Amounts are never invented by a
        language model. Optional dates from the dashboard period are included when both are set.
      </p>
      <form className="mt-5 grid gap-3" onSubmit={ask}>
        <label className="grid gap-1 text-sm font-medium">
          Question
          <textarea
            className="min-h-24 rounded-lg border border-slate-300 px-3 py-2"
            maxLength={2000}
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            required
          />
        </label>
        <button className="w-fit rounded-lg bg-emerald-900 px-4 py-2 font-medium text-white" disabled={busy}>
          Ask
        </button>
      </form>
      {answer ? (
        <div className="mt-6 space-y-4">
          <p className="text-sm leading-6 text-slate-800">{answer.answer}</p>
          <ul className="space-y-2">
            {answer.statements.map((statement, index) => (
              <li className="rounded-lg border border-slate-200 p-3 text-sm" key={`${statement.kind}-${index}`}>
                <span className="font-semibold">{statement.kind}</span>
                <p className="mt-1">{statement.text}</p>
              </li>
            ))}
          </ul>
          {answer.recommendations.length > 0 ? (
            <div>
              <h3 className="font-semibold">Recommended actions</h3>
              <ul className="mt-2 list-disc pl-5 text-sm">
                {answer.recommendations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}
          <button
            className="text-sm font-medium text-emerald-900 underline"
            onClick={() => void showEvidence(answer.evidence_ids)}
            type="button"
          >
            Show evidence ({answer.evidence_ids.length})
          </button>
        </div>
      ) : null}
      <EvidenceDialog evidence={evidence} onClose={() => setEvidence([])} />
    </section>
  );
}
