import { useEffect, useState } from "react";

type HealthResponse = {
  status: string;
  application: string;
  version: string;
};

type DemoUser = {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
};

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState("");
  const [demoUser, setDemoUser] = useState<DemoUser | null>(null);
  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState("");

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

  async function handleDemoLogin() {
    setLoginLoading(true);
    setLoginError("");

    try {
      const response = await fetch(`${API_URL}/api/auth/demo`, {
        method: "POST",
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || `Login failed: HTTP ${response.status}`);
      }

      const user = (await response.json()) as DemoUser;
      setDemoUser(user);
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "Demo login failed");
    } finally {
      setLoginLoading(false);
    }
  }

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
            Approval-first workspace
          </p>
          <h2 className="mt-3 text-3xl font-bold tracking-tight">
            Your social content, reviewed before publishing.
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
          </div>

          <div className="mt-8 border-t border-slate-200 pt-8">
            <h3 className="text-lg font-semibold">Demo access</h3>
            <p className="mt-2 text-sm text-slate-600">
              Continue using the PostGate demo reviewer account.
            </p>

            {!demoUser ? (
              <button
                onClick={handleDemoLogin}
                disabled={loginLoading}
                className="mt-5 rounded-lg bg-indigo-600 px-5 py-3 font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loginLoading ? "Signing in…" : "Continue as Demo Reviewer"}
              </button>
            ) : (
              <div className="mt-5 rounded-lg border border-emerald-200 bg-emerald-50 p-4">
                <p className="font-semibold text-emerald-800">Demo login successful</p>
                <p className="mt-2 text-sm text-slate-700">{demoUser.full_name}</p>
                <p className="text-sm text-slate-600">{demoUser.email}</p>
                <p className="mt-1 text-xs text-slate-500">User ID: {demoUser.id}</p>
              </div>
            )}

            {loginError && <p className="mt-3 text-sm text-red-600">{loginError}</p>}
            <p className="mt-4 text-xs text-slate-500">
              Demo access only. This flow does not provide production authentication.
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}

export default App;
