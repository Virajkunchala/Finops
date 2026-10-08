"use client";

import { useCallback, useEffect, useState } from "react";

import { FindingCard } from "@/components/findings/FindingCard";
import { useWorkspace } from "@/components/workspace/WorkspaceShell";
import { API } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import type { Finding, ReconciliationMatch } from "@/lib/types";

export default function FindingsPage() {
  const { organizationId, auth, canEdit, setMessage, busy, setBusy } = useWorkspace();
  const [matches, setMatches] = useState<ReconciliationMatch[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);

  const refresh = useCallback(async () => {
    const [matchResponse, findingResponse] = await Promise.all([
      fetch(`${API}/api/v1/organizations/${organizationId}/reconciliation/matches`, { credentials: "include" }),
      fetch(`${API}/api/v1/organizations/${organizationId}/findings`, { credentials: "include" }),
    ]);
    if (!matchResponse.ok || !findingResponse.ok) throw new Error("Could not load findings.");
    setMatches((await matchResponse.json()) as ReconciliationMatch[]);
    setFindings((await findingResponse.json()) as Finding[]);
  }, [organizationId]);

  useEffect(() => {
    refresh().catch((error: unknown) =>
      setMessage(error instanceof Error ? error.message : "Could not load findings."),
    );
  }, [refresh, setMessage]);

  async function runReconciliation() {
    setBusy(true);
    try {
      const response = await fetch(`${API}/api/v1/organizations/${organizationId}/reconciliation/run`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      const payload = (await response.json()) as {
        suggested_match_count: number;
        unmatched_bank_transaction_count: number;
        duplicate_candidate_count: number;
        detail?: string;
      };
      if (!response.ok) throw new Error(payload.detail ?? "Could not run reconciliation.");
      setMessage(
        `Found ${payload.suggested_match_count} candidate matches, ${payload.unmatched_bank_transaction_count} unmatched bank rows, and ${payload.duplicate_candidate_count} possible duplicates.`,
      );
      await refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
    } finally {
      setBusy(false);
    }
  }

  async function reviewMatch(matchId: string, status: "confirmed" | "dismissed") {
    setBusy(true);
    try {
      const response = await fetch(
        `${API}/api/v1/organizations/${organizationId}/reconciliation/matches/${matchId}`,
        {
          method: "PATCH",
          credentials: "include",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": auth.csrf_token },
          body: JSON.stringify({ status }),
        },
      );
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Could not update match.");
      }
      await refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">Reconciliation and findings</h2>
          <p className="mt-1 text-sm text-slate-500">Matching is deterministic; every candidate requires human review.</p>
        </div>
        {canEdit ? (
          <button
            className="rounded-lg bg-emerald-900 px-4 py-2 text-sm font-medium text-white"
            disabled={busy}
            onClick={() => void runReconciliation()}
          >
            Run reconciliation
          </button>
        ) : null}
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div>
          <h3 className="font-semibold">Match suggestions</h3>
          {matches.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">Import bank rows and invoices, then run reconciliation.</p>
          ) : (
            <ul className="mt-3 space-y-3">
              {matches.map((match) => (
                <li className="rounded-xl border border-slate-200 p-4" key={match.id}>
                  <p className="font-medium">
                    {match.bank_record.description} → {match.matched_record.description}
                  </p>
                  <p className="mt-1 text-sm">
                    {formatMoney(match.bank_record.amount, match.bank_record.currency)} ·{" "}
                    {(match.confidence * 100).toFixed(1)}% confidence
                  </p>
                  {match.status === "suggested" && canEdit ? (
                    <div className="mt-3 flex gap-2">
                      <button
                        className="rounded-md bg-emerald-900 px-3 py-1.5 text-xs font-medium text-white"
                        disabled={busy}
                        onClick={() => void reviewMatch(match.id, "confirmed")}
                      >
                        Confirm
                      </button>
                      <button
                        className="rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                        disabled={busy}
                        onClick={() => void reviewMatch(match.id, "dismissed")}
                      >
                        Dismiss
                      </button>
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h3 className="font-semibold">Findings</h3>
          {findings.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">No findings yet.</p>
          ) : (
            <ul className="mt-3 space-y-3">
              {findings.map((finding) => (
                <FindingCard key={finding.id} organizationId={organizationId} finding={finding} />
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
