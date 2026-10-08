"use client";

import Link from "next/link";
import { useParams, usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { API } from "@/lib/api";
import type { Auth, Org } from "@/lib/types";

type WorkspaceValue = {
  organizationId: string;
  auth: Auth;
  org: Org;
  role: string;
  canEdit: boolean;
  canManageProfile: boolean;
  periodStart: string;
  periodEnd: string;
  setPeriodStart: (value: string) => void;
  setPeriodEnd: (value: string) => void;
  message: string;
  setMessage: (value: string) => void;
  busy: boolean;
  setBusy: (value: boolean) => void;
};

const WorkspaceContext = createContext<WorkspaceValue | null>(null);

export function useWorkspace() {
  const value = useContext(WorkspaceContext);
  if (!value) throw new Error("Workspace context is missing.");
  return value;
}

function navClass(active: boolean) {
  return active
    ? "rounded-lg bg-emerald-900 px-3 py-2 text-sm font-medium text-white"
    : "rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-white";
}

export function WorkspaceShell({ children }: { children: ReactNode }) {
  const { organizationId } = useParams<{ organizationId: string }>();
  const pathname = usePathname();
  const router = useRouter();
  const [auth, setAuth] = useState<Auth | null>(null);
  const [org, setOrg] = useState<Org | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");

  const load = useCallback(async () => {
    const response = await fetch(`${API}/api/v1/auth/me`, { credentials: "include" });
    if (!response.ok) {
      router.replace("/login");
      return;
    }
    const authData = (await response.json()) as Auth;
    const membership = authData.memberships.find((item) => item.organization.id === organizationId);
    if (!membership) {
      router.replace("/login");
      return;
    }
    const orgResponse = await fetch(`${API}/api/v1/organizations/${organizationId}`, {
      credentials: "include",
    });
    if (!orgResponse.ok) throw new Error("Could not load this workspace.");
    setAuth(authData);
    setOrg((await orgResponse.json()) as Org);
  }, [organizationId, router]);

  useEffect(() => {
    let active = true;
    load()
      .catch((error: unknown) => {
        if (active) setMessage(error instanceof Error ? error.message : "Could not connect to the API.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [load]);

  const value = useMemo(() => {
    if (!auth || !org) return null;
    const role = auth.memberships.find((item) => item.organization.id === organizationId)?.role ?? "viewer";
    return {
      organizationId,
      auth,
      org,
      role,
      canEdit: role !== "viewer",
      canManageProfile: role === "owner" || role === "admin",
      periodStart,
      periodEnd,
      setPeriodStart,
      setPeriodEnd,
      message,
      setMessage,
      busy,
      setBusy,
    };
  }, [auth, busy, message, org, organizationId, periodEnd, periodStart]);

  if (loading) return <main className="min-h-screen bg-[#f5f7f4] p-10">Loading workspace…</main>;
  if (!value) return <main className="min-h-screen bg-[#f5f7f4] p-10">{message || "Opening workspace…"}</main>;

  const base = `/workspaces/${organizationId}`;
  const links = [
    [base, "Dashboard"],
    [`${base}/uploads`, "Uploads"],
    [`${base}/findings`, "Findings"],
    [`${base}/ask`, "Ask Finance"],
    [`${base}/brief`, "Monthly brief"],
  ] as const;

  return (
    <WorkspaceContext.Provider value={value}>
      <main className="min-h-screen bg-[#f5f7f4] px-5 py-8 text-slate-950 sm:px-8">
        <div className="mx-auto max-w-7xl">
          <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-5">
            <div>
              <Link className="text-sm font-medium text-emerald-900" href="/login">
                ← Workspaces
              </Link>
              <h1 className="mt-2 text-3xl font-semibold">{value.org.name}</h1>
              <p className="mt-1 text-sm text-slate-500">What needs your attention</p>
            </div>
            <label className="grid gap-1 text-xs font-medium text-slate-500">
              Switch workspace
              <select
                className="min-w-56 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                value={organizationId}
                onChange={(event) => router.push(`/workspaces/${event.target.value}`)}
              >
                {value.auth.memberships.map(({ organization }) => (
                  <option key={organization.id} value={organization.id}>
                    {organization.name}
                  </option>
                ))}
              </select>
            </label>
          </header>
          <nav className="mt-5 flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-2">
            {links.map(([href, label]) => (
              <Link className={navClass(pathname === href)} href={href} key={href}>
                {label}
              </Link>
            ))}
          </nav>
          {value.message && (
            <p aria-live="polite" className="mt-5 rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-950">
              {value.message}
            </p>
          )}
          <div className="mt-6">{children}</div>
        </div>
      </main>
    </WorkspaceContext.Provider>
  );
}
