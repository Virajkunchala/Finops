"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { AttentionList } from "@/components/dashboard/AttentionList";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { useWorkspace } from "@/components/workspace/WorkspaceShell";
import { API } from "@/lib/api";
import type { Dashboard, Finding, Org } from "@/lib/types";

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

export default function DashboardPage() {
  const {
    organizationId,
    auth,
    org,
    canManageProfile,
    periodStart,
    periodEnd,
    setPeriodStart,
    setPeriodEnd,
    setMessage,
    busy,
    setBusy,
  } = useWorkspace();
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [profile, setProfile] = useState({
    name: org.name,
    industry: org.industry ?? "",
    financial_year_start_month: org.financial_year_start_month,
    currency: org.currency,
    gstin: org.gstin ?? "",
  });

  const refresh = useCallback(async () => {
    const params = new URLSearchParams();
    if (periodStart) params.set("start_date", periodStart);
    if (periodEnd) params.set("end_date", periodEnd);
    const suffix = params.size ? `?${params}` : "";
    const [dashboardResponse, findingsResponse] = await Promise.all([
      fetch(`${API}/api/v1/organizations/${organizationId}/dashboard${suffix}`, { credentials: "include" }),
      fetch(`${API}/api/v1/organizations/${organizationId}/findings`, { credentials: "include" }),
    ]);
    if (!dashboardResponse.ok || !findingsResponse.ok) throw new Error("Could not load workspace data.");
    setDashboard((await dashboardResponse.json()) as Dashboard);
    setFindings((await findingsResponse.json()) as Finding[]);
  }, [organizationId, periodEnd, periodStart]);

  useEffect(() => {
    refresh().catch((error: unknown) =>
      setMessage(error instanceof Error ? error.message : "Could not load dashboard."),
    );
  }, [refresh, setMessage]);

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      const response = await fetch(`${API}/api/v1/organizations/${organizationId}`, {
        method: "PATCH",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": auth.csrf_token },
        body: JSON.stringify({ ...profile, gstin: profile.gstin || null }),
      });
      const payload = (await response.json()) as Org & { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Could not save profile.");
      setMessage("Workspace details saved.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
    } finally {
      setBusy(false);
    }
  }

  const metrics = dashboard
    ? ([
        ["Sales invoices", dashboard.sales_invoices],
        ["Expenses", dashboard.expenses],
        [
          "Sales less expenses",
          {
            amount: dashboard.indicative_profit,
            currency: dashboard.currency,
            record_count: dashboard.sales_invoices.record_count + dashboard.expenses.record_count,
          },
        ],
        ["Purchase bills", dashboard.purchase_bills],
        ["Bank inflows", dashboard.bank_inflows],
        ["Bank outflows", dashboard.bank_outflows],
        ["Unmatched sales invoices", dashboard.unmatched_receivables],
        ["Past-due unmatched invoices", dashboard.overdue_receivables],
        ["Unmatched purchase bills", dashboard.unmatched_payables],
        ["Past-due unmatched bills", dashboard.overdue_payables],
      ] as const)
    : [];

  return (
    <div className="grid gap-7">
      {dashboard ? (
        <AttentionList organizationId={organizationId} dashboard={dashboard} findings={findings} />
      ) : null}
      <section>
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-2xl font-semibold">Financial overview</h2>
            <p className="mt-1 text-sm text-slate-500">
              Records in this period: {dashboard?.first_record_date ?? "—"} to {dashboard?.last_record_date ?? "—"}.
            </p>
          </div>
          <p className="text-sm text-slate-500">{dashboard?.imported_record_count ?? 0} records</p>
        </div>
        <div className="mt-4 flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4">
          <label className="grid gap-1 text-sm">
            From
            <input
              className="rounded-lg border border-slate-300 px-3 py-2"
              type="date"
              value={periodStart}
              onChange={(event) => setPeriodStart(event.target.value)}
            />
          </label>
          <label className="grid gap-1 text-sm">
            Through
            <input
              className="rounded-lg border border-slate-300 px-3 py-2"
              type="date"
              value={periodEnd}
              onChange={(event) => setPeriodEnd(event.target.value)}
            />
          </label>
          <button
            className="rounded-lg bg-emerald-900 px-4 py-2 text-sm font-medium text-white"
            disabled={busy}
            onClick={() => void refresh()}
          >
            Apply period
          </button>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {metrics.map(([label, metric]) => (
            <MetricCard
              key={label}
              label={label}
              metric={metric}
              currency={dashboard?.currency ?? "INR"}
              note={label === "Sales less expenses" ? `Indicative only: ${dashboard?.indicative_profit_basis}` : undefined}
            />
          ))}
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Bank net movement: {dashboard ? dashboard.bank_net_movement : "—"}. It is a movement total, not an account
          balance. Unmatched amounts ignore partial or unimported payments.
        </p>
      </section>
      {dashboard?.previous_period ? (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="font-semibold">Compared with previous period</h2>
          <p className="mt-1 text-xs text-slate-500">
            Previous dates: {dashboard.previous_period.previous_start_date} to{" "}
            {dashboard.previous_period.previous_end_date}.
          </p>
        </section>
      ) : null}
      <form className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={saveProfile}>
        <h2 className="text-xl font-semibold">Business profile</h2>
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <label className="grid gap-1 text-sm font-medium sm:col-span-2">
            Business name
            <input
              className="rounded-lg border border-slate-300 px-3 py-2"
              value={profile.name}
              onChange={(event) => setProfile({ ...profile, name: event.target.value })}
              maxLength={150}
              required
            />
          </label>
          <label className="grid gap-1 text-sm font-medium sm:col-span-2">
            Industry
            <input
              className="rounded-lg border border-slate-300 px-3 py-2"
              value={profile.industry}
              onChange={(event) => setProfile({ ...profile, industry: event.target.value })}
              maxLength={100}
            />
          </label>
          <label className="grid gap-1 text-sm font-medium">
            Financial year starts
            <select
              className="rounded-lg border border-slate-300 bg-white px-3 py-2"
              value={profile.financial_year_start_month}
              onChange={(event) =>
                setProfile({ ...profile, financial_year_start_month: Number(event.target.value) })
              }
            >
              {MONTHS.map((month, index) => (
                <option key={month} value={index + 1}>
                  {month}
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-sm font-medium">
            Currency
            <input
              className="rounded-lg border border-slate-300 px-3 py-2 uppercase"
              value={profile.currency}
              onChange={(event) => setProfile({ ...profile, currency: event.target.value.toUpperCase() })}
              minLength={3}
              maxLength={3}
              required
            />
          </label>
          <label className="grid gap-1 text-sm font-medium sm:col-span-2">
            GSTIN (optional)
            <input
              className="rounded-lg border border-slate-300 px-3 py-2 uppercase"
              value={profile.gstin}
              onChange={(event) => setProfile({ ...profile, gstin: event.target.value.toUpperCase() })}
              minLength={15}
              maxLength={15}
            />
          </label>
        </div>
        {canManageProfile ? (
          <button className="mt-5 rounded-lg bg-emerald-900 px-4 py-2 font-medium text-white" disabled={busy}>
            Save profile
          </button>
        ) : null}
      </form>
    </div>
  );
}
