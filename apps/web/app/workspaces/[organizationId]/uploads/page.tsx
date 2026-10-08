"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { EvidenceDialog } from "@/components/evidence/EvidenceDialog";
import { useWorkspace } from "@/components/workspace/WorkspaceShell";
import { API } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { SOURCE_TYPES, type Evidence, type FileRow, type Preview, type RecordRow, type SourceType } from "@/lib/types";

export default function UploadsPage() {
  const { organizationId, auth, canEdit, periodStart, periodEnd, setMessage, busy, setBusy } = useWorkspace();
  const [sourceType, setSourceType] = useState<SourceType>("bank_transaction");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [files, setFiles] = useState<FileRow[]>([]);
  const [records, setRecords] = useState<RecordRow[]>([]);
  const [evidence, setEvidence] = useState<Evidence[]>([]);

  const refresh = useCallback(async () => {
    const params = new URLSearchParams({ limit: "100" });
    if (periodStart) params.set("start_date", periodStart);
    if (periodEnd) params.set("end_date", periodEnd);
    const [fileResponse, recordResponse] = await Promise.all([
      fetch(`${API}/api/v1/organizations/${organizationId}/imports`, { credentials: "include" }),
      fetch(`${API}/api/v1/organizations/${organizationId}/records?${params}`, { credentials: "include" }),
    ]);
    if (!fileResponse.ok || !recordResponse.ok) throw new Error("Could not load imports.");
    setFiles((await fileResponse.json()) as FileRow[]);
    setRecords((await recordResponse.json()) as RecordRow[]);
  }, [organizationId, periodEnd, periodStart]);

  useEffect(() => {
    refresh().catch((error: unknown) =>
      setMessage(error instanceof Error ? error.message : "Could not load uploads."),
    );
  }, [refresh, setMessage]);

  async function validateCsv(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = event.currentTarget.elements.namedItem("csv") as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    setBusy(true);
    setPreview(null);
    try {
      const response = await fetch(
        `${API}/api/v1/organizations/${organizationId}/imports?source_type=${sourceType}`,
        {
          method: "PUT",
          credentials: "include",
          headers: {
            "Content-Type": file.name.toLowerCase().endsWith(".xlsx")
              ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              : "text/csv",
            "X-File-Name": encodeURIComponent(file.name),
            "X-CSRF-Token": auth.csrf_token,
          },
          body: file,
        },
      );
      const payload = (await response.json()) as Preview & { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Could not validate file.");
      setPreview(payload);
      setMessage("Review row errors before importing valid rows.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
    } finally {
      setBusy(false);
      input.value = "";
    }
  }

  async function processImport() {
    if (!preview) return;
    setBusy(true);
    try {
      const response = await fetch(
        `${API}/api/v1/organizations/${organizationId}/imports/${preview.source_file_id}/process`,
        { method: "POST", credentials: "include", headers: { "X-CSRF-Token": auth.csrf_token } },
      );
      const payload = (await response.json()) as {
        imported_record_count: number;
        skipped_invalid_rows: number;
        detail?: string;
      };
      if (!response.ok) throw new Error(payload.detail ?? "Could not process import.");
      setPreview(null);
      setMessage(`Imported ${payload.imported_record_count} rows; skipped ${payload.skipped_invalid_rows} invalid rows.`);
      await refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
    } finally {
      setBusy(false);
    }
  }

  async function viewEvidence(recordId: string) {
    const response = await fetch(
      `${API}/api/v1/organizations/${organizationId}/records/${recordId}/evidence`,
      { credentials: "include" },
    );
    const payload = (await response.json()) as Evidence & { detail?: string };
    if (!response.ok) {
      setMessage(payload.detail ?? "Could not load evidence.");
      return;
    }
    setEvidence([payload]);
  }

  function downloadTemplate() {
    const headers =
      sourceType === "bank_transaction"
        ? "date,description,amount,direction,reference,counterparty"
        : "date,due_date,description,amount,reference,counterparty";
    const url = URL.createObjectURL(new Blob([`${headers}\n`], { type: "text/csv" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${sourceType}-template.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="grid gap-7">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold">Upload financial data</h2>
            <p className="mt-1 text-sm text-slate-500">CSV or XLSX · 5 MB max · original row references are retained.</p>
          </div>
          <button className="text-sm font-medium text-emerald-900 underline" onClick={downloadTemplate} type="button">
            Download CSV template
          </button>
        </div>
        <form className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={validateCsv}>
          <label className="grid flex-1 gap-1 text-sm font-medium">
            Data type
            <select
              className="rounded-lg border border-slate-300 bg-white px-3 py-2"
              value={sourceType}
              onChange={(event) => setSourceType(event.target.value as SourceType)}
            >
              {SOURCE_TYPES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          {canEdit ? (
            <label className="grid flex-1 gap-1 text-sm font-medium">
              CSV or XLSX file
              <input
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                name="csv"
                type="file"
                required
              />
            </label>
          ) : null}
          {canEdit ? (
            <button className="rounded-lg bg-emerald-900 px-4 py-2.5 font-medium text-white" disabled={busy}>
              Validate file
            </button>
          ) : null}
        </form>
        {preview ? (
          <div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4">
            <p className="font-medium">{preview.filename}</p>
            <p className="mt-1 text-sm">
              {preview.valid_row_count} valid · {preview.invalid_row_count} invalid of {preview.row_count} rows
            </p>
            {canEdit && preview.valid_row_count > 0 ? (
              <button
                className="mt-3 rounded-lg bg-emerald-900 px-4 py-2 text-sm font-medium text-white"
                disabled={busy}
                onClick={() => void processImport()}
                type="button"
              >
                Import valid rows
              </button>
            ) : null}
            {preview.issues.length > 0 ? (
              <ul className="mt-3 max-h-36 overflow-auto text-sm">
                {preview.issues.map((issue, index) => (
                  <li key={`${issue.row_number}-${issue.field}-${index}`}>
                    Row {issue.row_number}, {issue.field}: {issue.message}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
      </section>
      <section className="grid gap-7 lg:grid-cols-[0.7fr_1.3fr]">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold">Import history</h2>
          {files.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">No files uploaded yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {files.map((file) => (
                <li className="py-3" key={file.id}>
                  <p className="break-all text-sm font-medium">{file.filename}</p>
                  <p className="mt-1 text-xs capitalize text-slate-500">
                    {file.source_type.replaceAll("_", " ")} · {file.status} · {file.valid_row_count}/{file.row_count}{" "}
                    valid
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold">Imported records</h2>
          {records.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">Validate and import a file to see records here.</p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="text-xs uppercase text-slate-500">
                  <tr>
                    <th className="pb-3 pr-3">Date</th>
                    <th className="pb-3 pr-3">Type</th>
                    <th className="pb-3 pr-3">Description</th>
                    <th className="pb-3 pr-3">Amount</th>
                    <th className="pb-3">Source</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {records.map((row) => (
                    <tr key={row.id}>
                      <td className="whitespace-nowrap py-3 pr-3">{row.record_date}</td>
                      <td className="py-3 pr-3 capitalize">{row.record_type.replaceAll("_", " ")}</td>
                      <td className="py-3 pr-3">{row.description}</td>
                      <td className="whitespace-nowrap py-3 pr-3">
                        {formatMoney(row.amount, row.currency)}
                      </td>
                      <td className="py-3 text-xs text-slate-500">
                        row {row.source_row_number}
                        <button
                          className="mt-1 block text-emerald-900 underline"
                          onClick={() => void viewEvidence(row.id)}
                        >
                          View evidence
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>
      <EvidenceDialog evidence={evidence} onClose={() => setEvidence([])} />
    </div>
  );
}
