import { useEffect, useState } from "react";

type HealthResponse = {
  status: string;
  application: string;
  version: string;
};

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    fetch(`${API_URL}/api/health`)
      .then((response) => {
        if (!response.ok) throw new Error(`API returned HTTP ${response.status}`);
        return response.json() as Promise<HealthResponse>;
      })
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch((err: Error) => {
        if (active) setError(err.message);
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="min-h-screen px-6 py-10 md:px-12">
      <div className="mx-auto max-w-6xl">
        <header className="flex items-center justify-between border-b border-slate-200 pb-6">
          <div>
            <p className="text-sm font-semibold tracking-wide text-indigo-600">POSTGATE AI</p>
            <h1 className="mt-1 text-2xl font-bold tracking-tight">Content operations</h1>
          </div>
          <span className="rounded-full bg-white px-4 py-2 text-sm text-slate-600 shadow-sm">
            Development
          </span>
        </header>

        <section className="mt-12 rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-semibold uppercase tracking-wider text-slate-500">
            Infrastructure check
          </p>
          <h2 className="mt-3 text-3xl font-bold tracking-tight">
            Your approval-first publishing workspace starts here.
          </h2>
          <p className="mt-3 max-w-2xl leading-7 text-slate-600">
            Create AI-assisted content, review every version, and publish only after approval.
          </p>

          <div className="mt-8 rounded-xl bg-slate-50 p-5">
            <div className="flex items-center gap-3">
              <span className={`h-3 w-3 rounded-full ${health ? "bg-emerald-500" : error ? "bg-red-500" : "bg-amber-400"}`} />
              <span className="font-semibold">
                {health ? "API connected" : error ? "API connection failed" : "Connecting to API…"}
              </span>
            </div>
            {health && (
              <p className="mt-2 text-sm text-slate-600">
                {health.application} · {health.status} · v{health.version}
              </p>
            )}
            {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
            <p className="mt-2 text-xs text-slate-400">Endpoint: {API_URL}/api/health</p>
          </div>
        </section>
      </div>
    </main>
  );
}

export default App;
