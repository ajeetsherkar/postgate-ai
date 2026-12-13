import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";

function date(value: string | null | undefined) {
  return value ? new Date(value).toLocaleString() : "—";
}

function State({ value }: { value: string }) {
  return (
    <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold capitalize text-slate-700">
      {value}
    </span>
  );
}

export default function PostDetailsPage() {
  const { postId = "" } = useParams();

  const versionsQuery = useQuery({
    queryKey: ["postVersions", postId],
    queryFn: () => api.postVersions(postId),
    enabled: Boolean(postId),
  });
  const approvalsQuery = useQuery({
    queryKey: ["postApprovals", postId],
    queryFn: () => api.postApprovals(postId),
    enabled: Boolean(postId),
  });
  const jobsQuery = useQuery({
    queryKey: ["publishingJobs", postId],
    queryFn: () => api.publishingJobs(postId),
    enabled: Boolean(postId),
    refetchInterval: 5000,
  });

  const loading = versionsQuery.isLoading || approvalsQuery.isLoading || jobsQuery.isLoading;
  const error = versionsQuery.error ?? approvalsQuery.error ?? jobsQuery.error;
  const versions = versionsQuery.data ?? [];
  const approvals = approvalsQuery.data ?? [];
  const jobs = jobsQuery.data ?? [];

  if (loading) {
    return <p className="p-6 text-sm text-slate-500">Loading post history...</p>;
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
        Could not load post details: {error.message}
        <button
          onClick={() => {
            void versionsQuery.refetch();
            void approvalsQuery.refetch();
            void jobsQuery.refetch();
          }}
          className="ml-3 font-semibold underline"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-7">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/dashboard" className="text-sm font-medium text-indigo-600">
            ← Dashboard
          </Link>
          <h1 className="mt-2 text-3xl font-bold text-slate-900">Post details</h1>
          <p className="mt-1 break-all font-mono text-xs text-slate-500">{postId}</p>
        </div>
        <Link
          to={`/review?post=${encodeURIComponent(postId)}`}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
        >
          Open in Review
        </Link>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold text-slate-900">Version history</h2>
        {versions.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No versions found.</p>
        ) : (
          <div className="mt-4 space-y-4">
            {versions.map((version) => (
              <article key={version.id} className="border-l-2 border-indigo-200 pl-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-semibold text-slate-800">
                    Version {version.version_number}
                  </h3>
                  <span className="text-xs text-slate-500">{date(version.created_at)}</span>
                </div>
                <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
                  {version.caption}
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Claim check: {version.claim_check?.status ?? "Unavailable"}
                  {" · "}Platforms: {version.platforms.join(", ")}
                </p>
                {version.claim_check?.warnings?.length > 0 && (
                  <ul className="mt-2 list-disc pl-5 text-xs text-amber-700">
                    {version.claim_check.warnings.map((warning, index) => (
                      <li key={`${version.id}-${index}`}>{warning.claim}: {warning.reason}</li>
                    ))}
                  </ul>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold text-slate-900">Approval timeline</h2>
        {approvals.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No approval decisions recorded.</p>
        ) : (
          <div className="mt-4 space-y-3">
            {approvals.map((approval) => {
              const version = versions.find((item) => item.id === approval.post_version_id);
              return (
                <div key={approval.id} className="rounded-lg bg-slate-50 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <State value={approval.status} />
                      <span className="text-sm font-medium">Version {version?.version_number ?? "—"}</span>
                    </div>
                    <span className="text-xs text-slate-500">{date(approval.created_at)}</span>
                  </div>
                  {approval.comment && <p className="mt-2 text-sm text-slate-600">{approval.comment}</p>}
                </div>
              );
            })}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-bold text-slate-900">Publishing attempt timeline</h2>
          <span className="text-xs text-slate-500">Auto-refreshes every 5 seconds</span>
        </div>
        {jobs.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No publishing jobs recorded.</p>
        ) : (
          <div className="mt-4 space-y-5">
            {jobs.map((job) => {
              const version = versions.find((item) => item.id === job.post_version_id);
              return (
                <article key={job.id} className="rounded-lg border border-slate-200 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-semibold capitalize text-slate-800">
                      {job.platform} · Version {version?.version_number ?? "—"}
                    </div>
                    <State value={job.status} />
                  </div>
                  <div className="mt-2 grid gap-1 text-xs text-slate-500 sm:grid-cols-2">
                    <p>Created: {date(job.created_at)}</p>
                    <p>Scheduled: {date(job.scheduled_at ?? job.next_run_at)}</p>
                    <p>Total attempts: {job.attempts}</p>
                    <p>External post: {job.external_post_id ?? "—"}</p>
                  </div>
                  {job.last_error && (
                    <p className="mt-2 text-xs text-red-700">Latest error: {job.last_error}</p>
                  )}
                  <div className="mt-4 space-y-2">
                    <h3 className="text-sm font-semibold text-slate-700">Attempts</h3>
                    {job.attempts_log.length === 0 ? (
                      <p className="text-xs text-slate-500">No execution attempts recorded yet.</p>
                    ) : job.attempts_log.map((attempt) => (
                      <div key={attempt.id} className="flex flex-wrap items-start justify-between gap-2 rounded-md bg-slate-50 p-3 text-xs">
                        <div>
                          <span className="font-semibold">Attempt {attempt.attempt_number}</span>
                          <span className="ml-2"><State value={attempt.status} /></span>
                          {attempt.error_message && <p className="mt-2 text-red-700">{attempt.error_message}</p>}
                        </div>
                        <span className="text-slate-500">
                          {date(attempt.started_at)}{attempt.finished_at ? ` – ${date(attempt.finished_at)}` : ""}
                        </span>
                      </div>
                    ))}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
