"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";

const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Membership = {
  organization: { id: string; name: string; created_at?: string };
  role: "owner" | "admin" | "finance_user" | "viewer";
};

type AuthState = {
  user: { id: string; email: string };
  memberships: Membership[];
  csrf_token: string;
};

export default function LoginPage() {
  const [auth, setAuth] = useState<AuthState | null>(null);
  const [registerMode, setRegisterMode] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [organizationName, setOrganizationName] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function refreshSession() {
    const response = await fetch(`${apiBase}/api/v1/auth/me`, { credentials: "include" });
    if (!response.ok) {
      setAuth(null);
      return;
    }
    setAuth((await response.json()) as AuthState);
  }

  useEffect(() => {
    let active = true;
    fetch(`${apiBase}/api/v1/auth/me`, { credentials: "include" })
      .then(async (response) => {
        if (response.ok) {
          const payload = (await response.json()) as AuthState;
          if (active) setAuth(payload);
        }
      })
      .catch(() => {
        if (active) setMessage("Could not connect to the FinPilot API.");
      });
    return () => {
      active = false;
    };
  }, []);

  async function submitAuthentication(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    const path = registerMode ? "register" : "login";
    const body = registerMode
      ? { email, password, organization_name: organizationName }
      : { email, password };
    try {
      const response = await fetch(`${apiBase}/api/v1/auth/${path}`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const payload = (await response.json()) as AuthState | { detail?: string };
      if (!response.ok) {
        setMessage("detail" in payload ? payload.detail ?? "Request failed." : "Request failed.");
        return;
      }
      setAuth(payload as AuthState);
      setPassword("");
      setMessage("");
    } catch {
      setMessage("Could not connect to the FinPilot API.");
    } finally {
      setBusy(false);
    }
  }

  async function createWorkspace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!auth) return;
    setBusy(true);
    setMessage("");
    try {
      const response = await fetch(`${apiBase}/api/v1/organizations`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": auth.csrf_token,
        },
        body: JSON.stringify({ name: organizationName }),
      });
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        setMessage(payload.detail ?? "Could not create workspace.");
        return;
      }
      setOrganizationName("");
      await refreshSession();
      setMessage("Workspace created.");
    } catch {
      setMessage("Could not connect to the FinPilot API.");
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    if (!auth) return;
    setBusy(true);
    try {
      const response = await fetch(`${apiBase}/api/v1/auth/logout`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      if (response.ok) setAuth(null);
      else setMessage("Could not end the session. Refresh and try again.");
    } catch {
      setMessage("Could not connect to the FinPilot API.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#f5f7f4] px-6 py-10 text-slate-950 sm:px-10">
      <div className="mx-auto max-w-3xl">
        <Link className="text-sm font-semibold text-emerald-900" href="/">
          ← FinPilot
        </Link>
        <section className="mt-8 rounded-3xl border border-slate-200 bg-white p-7 shadow-sm sm:p-10">
          {auth ? (
            <>
              <p className="text-sm font-medium text-emerald-800">Signed in</p>
              <h1 className="mt-2 text-3xl font-semibold tracking-tight">Your workspaces</h1>
              <p className="mt-2 text-slate-600">{auth.user.email}</p>
              <ul className="mt-7 divide-y divide-slate-200">
                {auth.memberships.map(({ organization, role }) => (
                  <li className="flex items-center justify-between gap-4 py-4" key={organization.id}>
                    <Link
                      className="font-medium text-emerald-900 underline-offset-4 hover:underline"
                      href={`/workspaces/${organization.id}`}
                    >
                      Open {organization.name}
                    </Link>
                    <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium capitalize text-emerald-900">
                      {role.replace("_", " ")}
                    </span>
                  </li>
                ))}
              </ul>
              <form className="mt-8 flex flex-col gap-3 sm:flex-row" onSubmit={createWorkspace}>
                <label className="sr-only" htmlFor="new-workspace">
                  New workspace name
                </label>
                <input
                  className="min-w-0 flex-1 rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-emerald-800"
                  id="new-workspace"
                  minLength={2}
                  maxLength={150}
                  onChange={(event) => setOrganizationName(event.target.value)}
                  placeholder="New workspace name"
                  required
                  value={organizationName}
                />
                <button
                  className="rounded-xl bg-emerald-900 px-5 py-3 font-medium text-white disabled:opacity-60"
                  disabled={busy}
                  type="submit"
                >
                  Create workspace
                </button>
              </form>
              <button
                className="mt-6 text-sm font-medium text-slate-600 underline underline-offset-4"
                disabled={busy}
                onClick={() => void logout()}
                type="button"
              >
                Sign out
              </button>
            </>
          ) : (
            <>
              <p className="text-sm font-medium uppercase tracking-[0.16em] text-emerald-800">
                M2 · Finance workspace
              </p>
              <h1 className="mt-3 text-3xl font-semibold tracking-tight">
                {registerMode ? "Create your workspace" : "Sign in to FinPilot"}
              </h1>
              <p className="mt-3 leading-7 text-slate-600">
                Sign in to review workspace imports, reporting periods, reconciliation suggestions,
                and their source evidence.
              </p>
              <form className="mt-8 grid gap-5" onSubmit={submitAuthentication}>
                <label className="grid gap-2 text-sm font-medium" htmlFor="email">
                  Email
                  <input
                    autoComplete="email"
                    className="rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-emerald-800"
                    id="email"
                    onChange={(event) => setEmail(event.target.value)}
                    required
                    type="email"
                    value={email}
                  />
                </label>
                <label className="grid gap-2 text-sm font-medium" htmlFor="password">
                  Password
                  <input
                    autoComplete={registerMode ? "new-password" : "current-password"}
                    className="rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-emerald-800"
                    id="password"
                    minLength={registerMode ? 12 : 1}
                    onChange={(event) => setPassword(event.target.value)}
                    required
                    type="password"
                    value={password}
                  />
                </label>
                {registerMode && (
                  <label className="grid gap-2 text-sm font-medium" htmlFor="organization-name">
                    Organization name
                    <input
                      className="rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-emerald-800"
                      id="organization-name"
                      maxLength={150}
                      minLength={2}
                      onChange={(event) => setOrganizationName(event.target.value)}
                      required
                      value={organizationName}
                    />
                  </label>
                )}
                <button
                  className="rounded-xl bg-emerald-900 px-5 py-3 font-medium text-white disabled:opacity-60"
                  disabled={busy}
                  type="submit"
                >
                  {busy ? "Please wait…" : registerMode ? "Create account" : "Sign in"}
                </button>
              </form>
              <button
                className="mt-6 text-sm font-medium text-emerald-900 underline underline-offset-4"
                onClick={() => {
                  setRegisterMode((current) => !current);
                  setMessage("");
                }}
                type="button"
              >
                {registerMode ? "Already have an account? Sign in" : "Create a new account"}
              </button>
            </>
          )}
          {message && (
            <p aria-live="polite" className="mt-5 rounded-xl bg-amber-50 p-4 text-sm text-amber-950">
              {message}
            </p>
          )}
        </section>
      </div>
    </main>
  );
}
