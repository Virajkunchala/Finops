import Link from "next/link";

export default function Home() {
  return (
    <main className="min-h-screen bg-[#f5f7f4] px-6 py-10 text-slate-950 sm:px-10">
      <div className="mx-auto flex min-h-[calc(100vh-5rem)] max-w-6xl flex-col">
        <header className="flex items-center gap-3">
          <div
            aria-hidden="true"
            className="grid size-10 place-items-center rounded-xl bg-emerald-900 text-lg font-semibold text-white"
          >
            F
          </div>
          <span className="text-lg font-semibold tracking-tight">FinPilot</span>
          <span className="rounded-full border border-emerald-900/15 bg-white px-3 py-1 text-xs font-medium text-emerald-900">
            M1 identity foundation
          </span>
        </header>

        <section className="grid flex-1 content-center gap-10 py-16 lg:grid-cols-[1.2fr_0.8fr] lg:items-center">
          <div className="max-w-2xl">
            <p className="mb-5 text-sm font-semibold uppercase tracking-[0.18em] text-emerald-800">
              AI finance operations for Indian SMEs
            </p>
            <h1 className="text-4xl font-semibold leading-tight tracking-tight sm:text-6xl">
              See what needs attention in your finances.
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-8 text-slate-600">
              FinPilot works on top of your existing financial data to explain what changed and
              prepare actions for your review.
            </p>
          </div>

          <aside className="rounded-3xl border border-slate-200 bg-white p-7 shadow-sm sm:p-9">
            <p className="text-sm font-medium text-slate-500">Development status</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight">Foundation is running</h2>
            <p className="mt-3 leading-7 text-slate-600">
              M1 adds account sign-in and organization workspaces with server-checked membership.
            </p>
            <div className="mt-7 grid gap-3">
              {["Next.js + TypeScript", "FastAPI service", "PostgreSQL configuration"].map(
                (item) => (
                  <div className="flex items-center gap-3 text-sm text-slate-700" key={item}>
                    <span className="size-2 rounded-full bg-emerald-600" aria-hidden="true" />
                    {item}
                  </div>
                ),
              )}
            </div>
            <Link className="mt-8 inline-flex rounded-xl bg-emerald-900 px-5 py-3 font-medium text-white" href="/login">
              Sign in or create an account
            </Link>
          </aside>
        </section>

        <footer className="border-t border-slate-200 pt-5 text-sm text-slate-500">
          M1 identity foundation · No financial workflows are enabled yet.
        </footer>
      </div>
    </main>
  );
}
