"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { EvidenceDialog } from "@/components/evidence/EvidenceDialog";
import { SeverityBadge } from "@/components/findings/SeverityBadge";
import { useWorkspace } from "@/components/workspace/WorkspaceShell";
import { API } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import type { Evidence, Finding } from "@/lib/types";

export default function FindingDetailPage() {
  const { findingId } = useParams<{ findingId: string }>();
  const { organizationId, auth, canEdit, setMessage, busy, setBusy } = useWorkspace();
  const [finding, setFinding] = useState<Finding | null>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [dialog, setDialog] = useState<Evidence[]>([]);

  const load = useCallback(async () => {
    const response = await fetch(
      `${API}/api/v1/organizations/${organizationId}/findings/${findingId}/evidence`,
      { credentials: "include" },
    );
    const payload = (await response.json()) as { finding: Finding; evidence: Evidence[]; detail?: string };
    if (!response.ok) throw new Error(payload.detail ?? "Could not load finding.");
    setFinding(payload.finding);
    setEvidence(payload.evidence);
  }, [findingId, organizationId]);

  useEffect(() => {
    load().catch((error: unknown) =>
      setMessage(error instanceof Error ? error.message : "Could not load finding."),
    );
  }, [load, setMessage]);

  async function reviewFinding(status: "in_review" | "resolved" | "dismissed") {
    setBusy(true);
    try {
      const response = await fetch(`${API}/api/v1/organizations/${organizationId}/findings/${findingId}`, {
        method: "PATCH",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": auth.csrf_token },
        body: JSON.stringify({ status }),
      });
      const payload = (await response.json()) as Finding & { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Could not update finding.");
      setFinding(payload);
      setMessage(`Finding marked ${status.replaceAll("_", " ")}.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
    } finally {
      setBusy(false);
    }
  }

  if (!finding) return <p>Loading finding…</p>;

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <Link className="text-sm text-emerald-900" href={`/workspaces/${organizationId}/findings`}>
        ← All findings
      </Link>
      <div className="mt-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold">{finding.title}</h2>
          <p className="mt-2 text-sm text-slate-700">{finding.description}</p>
        </div>
        <SeverityBadge severity={finding.severity} />
      </div>
      {finding.amount && finding.currency ? (
        <p className="mt-4 text-lg font-semibold">{formatMoney(finding.amount, finding.currency)}</p>
      ) : null}
      <p className="mt-2 text-xs capitalize text-slate-500">Status: {finding.status.replaceAll("_", " ")}</p>
      {canEdit && finding.status !== "resolved" && finding.status !== "dismissed" ? (
        <div className="mt-4 flex gap-2">
          <button
            className="rounded-md border border-slate-300 px-3 py-1.5 text-xs"
            disabled={busy}
            onClick={() => void reviewFinding("in_review")}
          >
            Mark in review
          </button>
          <button
            className="rounded-md bg-emerald-900 px-3 py-1.5 text-xs font-medium text-white"
            disabled={busy}
            onClick={() => void reviewFinding("resolved")}
          >
            Resolve
          </button>
          <button
            className="rounded-md border border-slate-300 px-3 py-1.5 text-xs"
            disabled={busy}
            onClick={() => void reviewFinding("dismissed")}
          >
            Dismiss
          </button>
        </div>
      ) : null}
      <h3 className="mt-8 font-semibold">Evidence chain</h3>
      <p className="mt-1 text-sm text-slate-500">Finding → normalized record → original uploaded row.</p>
      {evidence.length === 0 ? (
        <p className="mt-3 text-sm text-slate-500">No supporting source rows are available.</p>
      ) : (
        <ul className="mt-4 space-y-3">
          {evidence.map((item) => (
            <li className="rounded-xl border border-slate-200 p-4" key={item.record.id}>
              <p className="font-medium">
                {item.source_filename}
                {item.source_sheet ? ` · ${item.source_sheet}` : ""} · row {item.record.source_row_number}
              </p>
              <p className="mt-1 text-sm">
                {item.record.record_date} · {formatMoney(item.record.amount, item.record.currency)} ·{" "}
                {item.record.description}
              </p>
              <button
                className="mt-2 text-xs font-medium text-emerald-900 underline"
                onClick={() => setDialog([item])}
              >
                Show original row
              </button>
            </li>
          ))}
        </ul>
      )}
      <EvidenceDialog evidence={dialog} onClose={() => setDialog([])} />
    </section>
  );
}
