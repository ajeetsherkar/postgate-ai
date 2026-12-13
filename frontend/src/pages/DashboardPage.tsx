import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import type { PostResponse } from "../types/api";

const statusStyles: Record<string, string> = {
  draft: "bg-slate-100 text-slate-700",
  pending: "bg-amber-100 text-amber-800",
  approved: "bg-emerald-100 text-emerald-800",
  rejected: "bg-red-100 text-red-700",
  published: "bg-blue-100 text-blue-800",
  failed: "bg-red-100 text-red-700",
};

function formatDate(value: string) {
  return new Date(value).toLocaleString();
}

function StatCard({
  label,
  value,
}: {
  label: string;
  value: number;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-bold text-slate-900">{value}</p>
    </div>
  );
}

export default function DashboardPage() {
  const {
    data: posts = [],
    isLoading,
    isError,
    error,
    dataUpdatedAt,
    refetch,
    isFetching,
  } = useQuery({
    queryKey: ["posts"],
    queryFn: api.posts,
    refetchInterval: 5000,
  });

  const count = (status: string) =>
    posts.filter((post) => post.status.toLowerCase() === status).length;

  const statusSummary = [
    { label: "Draft", value: count("draft") },
    { label: "Pending", value: count("pending") },
    { label: "Approved", value: count("approved") },
    { label: "Published", value: count("published") },
    { label: "Rejected", value: count("rejected") },
    { label: "Failed", value: count("failed") },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">
            Dashboard
          </h1>
          <p className="mt-1 text-slate-500">
            Monitor your content and publishing workflow.
          </p>
        </div>
        <Link
          to="/create"
          className="rounded-lg bg-indigo-600 px-4 py-2.5 text-center text-sm font-semibold text-white hover:bg-indigo-700"
        >
          + Create content
        </Link>
      </div>

      {isError && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error instanceof Error ? error.message : "Unable to load dashboard."}
          <button
            onClick={() => void refetch()}
            className="ml-3 font-semibold underline"
          >
            Retry
          </button>
        </div>
      )}

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Total posts" value={posts.length} />
        <StatCard label="Approved" value={count("approved")} />
        <StatCard label="Published" value={count("published")} />
        <StatCard label="Needs attention" value={count("failed") + count("rejected")} />
      </section>

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold text-slate-900">Post status</h2>
          <span className="text-xs text-slate-500">Updates every 5 seconds</span>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {statusSummary.map((item) => (
            <div
              key={item.label}
              className="rounded-lg border border-slate-200 bg-white p-4"
            >
              <p className="text-sm text-slate-500">{item.label}</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                {item.value}
              </p>
            </div>
          ))}
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <h2 className="text-lg font-bold text-slate-900">Recent posts</h2>
          <div className="text-xs text-slate-500">
            {isFetching ? "Refreshing..." : "Live"}
            {dataUpdatedAt ? ` · Updated ${new Date(dataUpdatedAt).toLocaleTimeString()}` : ""}
          </div>
        </div>

        {isLoading ? (
          <div className="p-10 text-center text-slate-500">Loading posts...</div>
        ) : posts.length === 0 ? (
          <div className="p-10 text-center">
            <p className="font-medium text-slate-700">No posts yet</p>
            <p className="mt-1 text-sm text-slate-500">
              Create your first AI-powered post to see it here.
            </p>
            <Link to="/create" className="mt-4 inline-block text-sm font-semibold text-indigo-600">
              Create your first post
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3">Post ID</th>
                  <th className="px-5 py-3">Business ID</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Last updated</th>
                  <th className="px-5 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {[...posts]
                  .sort(
                    (a: PostResponse, b: PostResponse) =>
                      new Date(b.updated_at).getTime() -
                      new Date(a.updated_at).getTime(),
                  )
                  .map((post) => (
                    <tr key={post.id} className="hover:bg-slate-50">
                      <td className="whitespace-nowrap px-5 py-4 font-mono text-xs">
                        {post.id.slice(0, 8)}...
                      </td>
                      <td className="whitespace-nowrap px-5 py-4 font-mono text-xs">
                        {post.business_id.slice(0, 8)}...
                      </td>
                      <td className="whitespace-nowrap px-5 py-4">
                        <span
                          className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                            statusStyles[post.status.toLowerCase()] ??
                            "bg-slate-100 text-slate-700"
                          }`}
                        >
                          {post.status}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-5 py-4 text-slate-500">
                        {formatDate(post.updated_at)}
                      </td>
                      <td className="whitespace-nowrap px-5 py-4">
                        <div className="flex gap-3">
                          <Link
                            to={`/posts/${encodeURIComponent(post.id)}`}
                            className="font-semibold text-indigo-600 hover:text-indigo-800"
                          >
                            Details
                          </Link>
                          <Link
                            to={`/review?post=${encodeURIComponent(post.id)}`}
                            className="font-semibold text-slate-600 hover:text-slate-900"
                          >
                            Review
                          </Link>
                        </div>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
