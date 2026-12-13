import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Navigate, useNavigate } from "react-router-dom";
import { Activity, ArrowRight, ShieldCheck } from "lucide-react";
import { api } from "../lib/api";
import type { DemoUser } from "../types/api";

type LoginPageProps = {
  user: DemoUser | null;
  onLogin: (user: DemoUser) => void;
};

export default function LoginPage({ user, onLogin }: LoginPageProps) {
  const navigate = useNavigate();
  const [loginError, setLoginError] = useState("");

  const healthQuery = useQuery({
    queryKey: ["api-health"],
    queryFn: api.health,
    retry: 1,
  });

  const loginMutation = useMutation({
    mutationFn: api.demoLogin,
    onSuccess: (data) => {
      onLogin(data);
      navigate("/create");
    },
    onError: (error: Error) => {
      setLoginError(error.message);
    },
  });

  if (user) {
    return <Navigate to="/create" replace />;
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-5 py-12">
      <section className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-8 shadow-sm sm:p-10">
        <div className="mb-8">
          <p className="text-sm font-bold tracking-wide text-indigo-600">
            POSTGATE AI
          </p>
          <h1 className="mt-3 text-3xl font-bold tracking-tight">
            Content operations,
            <br />
            with an approval gate.
          </h1>
          <p className="mt-3 leading-7 text-slate-600">
            Generate social content, review every version, and publish only
            after approval.
          </p>
        </div>

        <div className="mb-6 rounded-xl bg-slate-50 p-4">
          <div className="flex items-center gap-3">
            <Activity
              size={18}
              className={
                healthQuery.isSuccess ? "text-emerald-600" : "text-amber-600"
              }
            />
            <span className="text-sm font-semibold">
              {healthQuery.isLoading
                ? "Connecting to API…"
                : healthQuery.isSuccess
                  ? "API connected"
                  : "API connection unavailable"}
            </span>
          </div>
          {healthQuery.isSuccess && (
            <p className="mt-2 text-xs text-slate-500">
              {healthQuery.data.application} · {healthQuery.data.status} · v
              {healthQuery.data.version}
            </p>
          )}
          {healthQuery.isError && (
            <p className="mt-2 text-sm text-red-600">
              {healthQuery.error.message}
            </p>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 p-5">
          <div className="flex items-center gap-2">
            <ShieldCheck size={19} className="text-indigo-600" />
            <h2 className="font-semibold">Demo reviewer access</h2>
          </div>
          <p className="mt-2 text-sm leading-6 text-slate-600">
            Continue with the configured PostGate demo reviewer account.
          </p>

          <button
            type="button"
            onClick={() => {
              setLoginError("");
              loginMutation.mutate();
            }}
            disabled={loginMutation.isPending}
            className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-3 font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loginMutation.isPending ? "Signing in…" : "Continue as Demo Reviewer"}
            {!loginMutation.isPending && <ArrowRight size={17} />}
          </button>

          {loginError && (
            <p role="alert" className="mt-3 text-sm text-red-600">
              {loginError}
            </p>
          )}
        </div>

        <p className="mt-6 text-xs leading-5 text-slate-500">
          Demo access only. This flow does not provide production
          authentication.
        </p>
      </section>
    </main>
  );
}
