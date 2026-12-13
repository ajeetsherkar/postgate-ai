import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileText,
  RefreshCw,
  Save,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { api } from "../lib/api";
import type { Platform, PublishJob } from "../types/api";

export default function ReviewPage() {
  const queryClient = useQueryClient();

  const [selectedPostId, setSelectedPostId] = useState("");
  const [selectedVersionId, setSelectedVersionId] = useState("");
  const [editorDrafts, setEditorDrafts] = useState<Record<string, {
    caption: string;
    hashtags: string;
    callToAction: string;
    platforms: Platform[];
  }>>({});
  const [regenerationTopic, setRegenerationTopic] = useState("");
  const [comment, setComment] = useState("");
  const [scheduledAtLocal, setScheduledAtLocal] = useState("");
  const [scheduleIsValid, setScheduleIsValid] = useState(false);
  const [publishingJobs, setPublishingJobs] = useState<PublishJob[]>([]);


  const postsQuery = useQuery({
    queryKey: ["posts"],
    queryFn: api.posts,
  });

  const posts = postsQuery.data ?? [];
  const selectedPost =
    posts.find((post) => post.id === selectedPostId) ?? posts[0];
  const activePostId = selectedPost?.id ?? "";

  const versionsQuery = useQuery({
    queryKey: ["postVersions", activePostId],
    queryFn: () => api.postVersions(activePostId),
    enabled: Boolean(activePostId),
  });

  const approvalsQuery = useQuery({
    queryKey: ["postApprovals", activePostId],
    queryFn: () => api.postApprovals(activePostId),
    enabled: Boolean(activePostId),
  });

  const versions = versionsQuery.data ?? [];
  const selectedVersion =
    versions.find((version) => version.id === selectedVersionId) ??
    versions[0];

  const editorDraft = selectedVersion
    ? editorDrafts[selectedVersion.id] ?? {
        caption: selectedVersion.caption ?? "",
        hashtags: (selectedVersion.hashtags ?? []).join(", "),
        callToAction: selectedVersion.call_to_action ?? "",
        platforms: selectedVersion.platforms ?? [],
      }
    : {
        caption: "",
        hashtags: "",
        callToAction: "",
        platforms: [] as Platform[],
      };

  const { caption, hashtags, callToAction, platforms } = editorDraft;

  const updateEditor = (changes: Partial<typeof editorDraft>) => {
    if (!selectedVersion) return;
    setEditorDrafts((current) => ({
      ...current,
      [selectedVersion.id]: { ...editorDraft, ...changes },
    }));
  };

  const editorIsDirty = Boolean(
    selectedVersion &&
    (caption !== (selectedVersion.caption ?? "") ||
      hashtags !== (selectedVersion.hashtags ?? []).join(", ") ||
      callToAction !== (selectedVersion.call_to_action ?? "") ||
      JSON.stringify(platforms) !== JSON.stringify(selectedVersion.platforms ?? []))
  );

  const refreshReviewData = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["posts"] }),
      queryClient.invalidateQueries({
        queryKey: ["postVersions", activePostId],
      }),
      queryClient.invalidateQueries({
        queryKey: ["postApprovals", activePostId],
      }),
    ]);
  };

  const editMutation = useMutation({
    mutationFn: () => {
      if (!selectedPost || !selectedVersion) {
        throw new Error("Select a post and version first.");
      }

      return api.editVersion(selectedPost.id, {
        caption,
        hashtags: hashtags
          .split(/[,\n]/)
          .map((tag) => tag.trim())
          .filter(Boolean)
          .map((tag) => tag.startsWith("#") ? tag : `#${tag}`),
        call_to_action: callToAction,
        platforms,
      });
    },
    onSuccess: async (newVersion) => {
      if (selectedVersion) {
        setEditorDrafts((current) => {
          const next = { ...current };
          delete next[selectedVersion.id];
          return next;
        });
      }
      setSelectedVersionId(newVersion.id);
      await refreshReviewData();
    },
  });

  const regenerateMutation = useMutation({
    mutationFn: () => {
      if (!selectedPost || !regenerationTopic.trim()) {
        throw new Error("Enter a topic before regenerating.");
      }

      return api.regenerate(selectedPost.id, {
        business_id: selectedPost.business_id,
        topic: regenerationTopic.trim(),
        objective: "engagement",
        platforms,
      });
    },
    onSuccess: async (newVersion) => {
      if (selectedVersion) {
        setEditorDrafts((current) => {
          const next = { ...current };
          delete next[selectedVersion.id];
          return next;
        });
      }
      setSelectedVersionId(newVersion.id);
      setRegenerationTopic("");
      await refreshReviewData();
    },
  });

  const approvalMutation = useMutation({
    mutationFn: (status: "approved" | "rejected") => {
      if (!selectedVersion) {
        throw new Error("Select a version first.");
      }

      return api.decideApproval({
        post_version_id: selectedVersion.id,
        status,
        comment: comment.trim() || undefined,
      });
    },
    onSuccess: async () => {
      setComment("");
      await refreshReviewData();
    },
  });

  const publishMutation = useMutation({
    mutationFn: () => {
      if (!selectedVersion || !publishable) {
        throw new Error("Select a claim-checked, approved version with no unsaved edits.");
      }
      return api.publishNow({
        post_version_id: selectedVersion.id,
        platforms: selectedVersion.platforms,
      });
    },
    onSuccess: (jobs) => setPublishingJobs(jobs),
  });

  const scheduleMutation = useMutation({
    mutationFn: () => {
      if (!selectedVersion || !publishable || !scheduleIsValid) {
        throw new Error("Choose a future schedule time for an approved version.");
      }
      return api.schedulePublish({
        post_version_id: selectedVersion.id,
        platforms: selectedVersion.platforms,
        scheduled_at: new Date(scheduledAtLocal).toISOString(),
      });
    },
    onSuccess: (jobs) => setPublishingJobs(jobs),
  });

  const togglePlatform = (platform: Platform) => {
    updateEditor({
      platforms: platforms.includes(platform)
        ? platforms.filter((item) => item !== platform)
        : [...platforms, platform],
    });
  };

  const claimCheck = selectedVersion?.claim_check;
  const claimPassed = claimCheck?.status === "passed";
  const latestApproval = (approvalsQuery.data ?? []).find(
    (approval) => approval.post_version_id === selectedVersion?.id,
  );
  const versionIsApproved = latestApproval?.status === "approved";
  const publishable = Boolean(
    selectedVersion &&
    claimPassed &&
    versionIsApproved &&
    !editorIsDirty &&
    selectedVersion.platforms.length > 0
  );

  const busy =
    editMutation.isPending ||
    regenerateMutation.isPending ||
    approvalMutation.isPending ||
    publishMutation.isPending ||
    scheduleMutation.isPending;

  if (postsQuery.isLoading) {
    return <p className="p-6 text-sm text-slate-500">Loading posts...</p>;
  }

  if (postsQuery.isError) {
    return (
      <div className="m-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        Could not load posts: {(postsQuery.error as Error).message}
      </div>
    );
  }

  if (posts.length === 0) {
    return (
      <div className="m-6 rounded-2xl border border-dashed border-slate-300 p-10 text-center">
        <FileText className="mx-auto mb-3 h-8 w-8 text-slate-400" />
        <h2 className="font-semibold text-slate-900">No posts to review</h2>
        <p className="mt-1 text-sm text-slate-500">
          Generate content from the Create page to see it here.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6 p-4 sm:p-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Review content</h1>
        <p className="mt-1 text-sm text-slate-500">
          Edit generated content, inspect claim checks, and approve or reject a specific version.
        </p>
      </div>

      {(editMutation.isError ||
        regenerateMutation.isError ||
        approvalMutation.isError ||
        publishMutation.isError ||
        scheduleMutation.isError ||
        versionsQuery.isError ||
        approvalsQuery.isError) && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {(
            editMutation.error ??
            regenerateMutation.error ??
            approvalMutation.error ??
            publishMutation.error ??
            scheduleMutation.error ??
            versionsQuery.error ??
            approvalsQuery.error
          )?.message ?? "Something went wrong."}
        </div>
      )}

      {(editMutation.isSuccess ||
        regenerateMutation.isSuccess ||
        approvalMutation.isSuccess ||
        publishMutation.isSuccess ||
        scheduleMutation.isSuccess) && (
        <div className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-700">
          Action completed successfully. Review the refreshed version and status.
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
        <aside className="space-y-3">
          <h2 className="font-semibold text-slate-900">Posts</h2>
          {posts.map((post) => (
            <button
              key={post.id}
              type="button"
              onClick={() => {
                setSelectedPostId(post.id);
                setSelectedVersionId("");
                setPublishingJobs([]);
              }}
              className={`w-full rounded-xl border p-4 text-left transition ${
                activePostId === post.id
                  ? "border-indigo-500 bg-indigo-50"
                  : "border-slate-200 bg-white hover:border-slate-400"
              }`}
            >
              <span className="block truncate text-sm font-medium text-slate-900">
                {post.id}
              </span>
              <span className="mt-1 block text-xs text-slate-500">
                Status: {post.status}
              </span>
              <span className="mt-1 block text-xs text-slate-400">
                Updated {new Date(post.updated_at).toLocaleString()}
              </span>
            </button>
          ))}
        </aside>

        <main className="min-w-0 space-y-5">
          {versionsQuery.isLoading ? (
            <p className="text-sm text-slate-500">Loading versions...</p>
          ) : versions.length === 0 ? (
            <p className="rounded-xl border border-slate-200 p-5 text-sm text-slate-500">
              No versions found for this post.
            </p>
          ) : (
            <>
              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="font-semibold text-slate-900">
                      Content version
                    </h2>
                    <p className="text-xs text-slate-500">
                      Select the exact version you want to review.
                    </p>
                  </div>
                  <select
                    value={selectedVersion?.id ?? ""}
                    onChange={(event) => {
                      setSelectedVersionId(event.target.value);
                      setPublishingJobs([]);
                    }}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {versions.map((version) => (
                      <option key={version.id} value={version.id}>
                        Version {version.version_number}
                      </option>
                    ))}
                  </select>
                </div>

                {selectedVersion && (
                  <div className="mt-5 space-y-4">
                    {editorIsDirty && (
                      <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
                        You have unsaved edits. Save them as a new version before leaving this selection.
                      </p>
                    )}
                    <div>
                      <label className="mb-1 block text-sm font-medium text-slate-700">
                        Caption
                      </label>
                      <textarea
                        value={caption}
                        onChange={(event) => updateEditor({ caption: event.target.value })}
                        rows={6}
                        className="w-full rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-indigo-500"
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-sm font-medium text-slate-700">
                        Hashtags
                      </label>
                      <textarea
                        value={hashtags}
                        onChange={(event) => updateEditor({ hashtags: event.target.value })}
                        rows={2}
                        placeholder="#coffee, #community"
                        className="w-full rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-indigo-500"
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-sm font-medium text-slate-700">
                        Call to action
                      </label>
                      <input
                        value={callToAction}
                        onChange={(event) => updateEditor({ callToAction: event.target.value })}
                        className="w-full rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-indigo-500"
                      />
                    </div>

                    <div>
                      <p className="mb-2 text-sm font-medium text-slate-700">
                        Platforms
                      </p>
                      <div className="flex flex-wrap gap-4">
                        {(["facebook", "instagram"] as Platform[]).map((platform) => (
                          <label
                            key={platform}
                            className="flex items-center gap-2 text-sm capitalize text-slate-700"
                          >
                            <input
                              type="checkbox"
                              checked={platforms.includes(platform)}
                              onChange={() => togglePlatform(platform)}
                            />
                            {platform}
                          </label>
                        ))}
                      </div>
                    </div>

                    <button
                      type="button"
                      disabled={busy || !caption.trim() || platforms.length === 0}
                      onClick={() => editMutation.mutate()}
                      className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <Save className="h-4 w-4" />
                      {editMutation.isPending ? "Saving..." : "Save as new version"}
                    </button>
                  </div>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-5 w-5 text-indigo-600" />
                  <h2 className="font-semibold text-slate-900">Claim check</h2>
                </div>
                <div className="mt-3 flex items-center gap-2 text-sm">
                  {claimPassed ? (
                    <CheckCircle2 className="h-5 w-5 text-green-600" />
                  ) : (
                    <AlertTriangle className="h-5 w-5 text-amber-600" />
                  )}
                  <span className="font-medium">
                    {claimCheck?.status ?? "Not available"}
                  </span>
                </div>
                {claimCheck?.warnings?.length ? (
                  <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-amber-800">
                    {claimCheck.warnings.map((warning, index) => (
                      <li key={`${index}-${warning.claim}`}>
                        <span className="font-medium">{warning.claim}</span>
                        <span>: {warning.reason}</span>
                        <span className="ml-2 text-xs uppercase">
                          {warning.severity}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-2 text-sm text-slate-500">
                    No claim warnings returned for this version.
                  </p>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="flex items-center gap-2">
                  <RefreshCw className="h-5 w-5 text-indigo-600" />
                  <h2 className="font-semibold text-slate-900">
                    Regenerate content
                  </h2>
                </div>
                <p className="mt-1 text-sm text-slate-500">
                  Provide a new topic or direction to create another version.
                </p>
                <div className="mt-3 flex flex-col gap-3 sm:flex-row">
                  <input
                    value={regenerationTopic}
                    onChange={(event) => setRegenerationTopic(event.target.value)}
                    placeholder="Enter a new content topic..."
                    className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                  />
                  <button
                    type="button"
                    disabled={busy || !regenerationTopic.trim()}
                    onClick={() => regenerateMutation.mutate()}
                    className="rounded-lg border border-indigo-200 px-4 py-2 text-sm font-medium text-indigo-700 hover:bg-indigo-50 disabled:opacity-50"
                  >
                    {regenerateMutation.isPending ? "Regenerating..." : "Regenerate"}
                  </button>
                </div>
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <h2 className="font-semibold text-slate-900">Review decision</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Approval applies only to the selected version.
                </p>
                <textarea
                  value={comment}
                  onChange={(event) => setComment(event.target.value)}
                  rows={2}
                  placeholder="Optional reviewer comment..."
                  className="mt-3 w-full rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-indigo-500"
                />
                <div className="mt-3 flex flex-wrap gap-3">
                  <button
                    type="button"
                    disabled={busy || !claimPassed || !selectedVersion}
                    onClick={() => approvalMutation.mutate("approved")}
                    className="inline-flex items-center gap-2 rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    Approve version
                  </button>
                  <button
                    type="button"
                    disabled={busy || !selectedVersion}
                    onClick={() => approvalMutation.mutate("rejected")}
                    className="inline-flex items-center gap-2 rounded-lg border border-red-200 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
                  >
                    <XCircle className="h-4 w-4" />
                    Reject version
                  </button>
                </div>
                {!claimPassed && (
                  <p className="mt-2 text-xs text-amber-700">
                    Approval is disabled because this version has not passed claim validation.
                  </p>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <h2 className="font-semibold text-slate-900">Publishing</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Publishing is available only for the exact approved version after claim validation.
                </p>
                <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm">
                  <p>Approval: <span className="font-medium capitalize">{latestApproval?.status ?? "Not approved"}</span></p>
                  <p>Claim check: <span className="font-medium">{claimCheck?.status ?? "Unavailable"}</span></p>
                  <p>Platforms: <span className="font-medium">{selectedVersion?.platforms.join(", ") || "None selected"}</span></p>
                </div>
                {editorIsDirty && (
                  <p className="mt-3 text-sm text-amber-700">Save your edits as a new version before publishing.</p>
                )}
                {!versionIsApproved && (
                  <p className="mt-3 text-sm text-amber-700">This version needs a latest approval decision before publishing.</p>
                )}
                {!claimPassed && (
                  <p className="mt-3 text-sm text-amber-700">Claim validation must pass before publishing.</p>
                )}
                <div className="mt-4">
                  <button
                    type="button"
                    disabled={busy || !publishable}
                    onClick={() => publishMutation.mutate()}
                    className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {publishMutation.isPending ? "Submitting..." : "Publish now"}
                  </button>
                </div>
                <div className="mt-4 space-y-2">
                  <label className="block text-sm font-medium text-slate-700" htmlFor="scheduled-publish-time">
                    Schedule date and time
                  </label>
                  <input
                    id="scheduled-publish-time"
                    type="datetime-local"
                    value={scheduledAtLocal}
                    onChange={(event) => {
                      const value = event.target.value;
                      const timestamp = value ? new Date(value).getTime() : Number.NaN;
                      setScheduledAtLocal(value);
                      setScheduleIsValid(
                        Number.isFinite(timestamp) && timestamp > Date.now(),
                      );
                    }}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm sm:max-w-sm"
                  />
                  <p className="text-xs text-slate-500">
                    Your local time is converted to UTC before scheduling. Choose a future time.
                  </p>
                  <button
                    type="button"
                    disabled={busy || !publishable || !scheduleIsValid}
                    onClick={() => scheduleMutation.mutate()}
                    className="rounded-lg border border-indigo-200 px-4 py-2 text-sm font-medium text-indigo-700 hover:bg-indigo-50 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {scheduleMutation.isPending ? "Scheduling..." : "Schedule publishing"}
                  </button>
                </div>
                {publishingJobs.length > 0 && (
                  <div className="mt-5 space-y-3">
                    <h3 className="text-sm font-semibold text-slate-800">Publishing jobs</h3>
                    {publishingJobs.map((job) => (
                      <div key={job.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                        <div className="flex flex-wrap justify-between gap-2">
                          <span className="font-medium capitalize">{job.platform}</span>
                          <span className="capitalize">{job.status}</span>
                        </div>
                        <p className="mt-1 text-xs text-slate-500">Attempts: {job.attempts}</p>
                        {(job.scheduled_at || job.next_run_at) && (
                          <p className="mt-1 text-xs text-slate-500">
                            Scheduled: {new Date(job.scheduled_at ?? job.next_run_at!).toLocaleString()}
                          </p>
                        )}
                        {job.last_error && (
                          <p className="mt-2 text-xs text-red-700">{job.last_error}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="flex items-center gap-2">
                  <Clock className="h-5 w-5 text-indigo-600" />
                  <h2 className="font-semibold text-slate-900">
                    Approval history
                  </h2>
                </div>
                {approvalsQuery.isLoading ? (
                  <p className="mt-3 text-sm text-slate-500">
                    Loading approval history...
                  </p>
                ) : (approvalsQuery.data ?? []).length === 0 ? (
                  <p className="mt-3 text-sm text-slate-500">
                    No approval decisions recorded yet.
                  </p>
                ) : (
                  <div className="mt-3 space-y-3">
                    {(approvalsQuery.data ?? []).map((approval) => (
                      <div
                        key={approval.id}
                        className="rounded-lg bg-slate-50 p-3 text-sm"
                      >
                        <div className="flex flex-wrap justify-between gap-2">
                          <span className="font-medium capitalize text-slate-800">
                            {approval.status}
                          </span>
                          <span className="text-xs text-slate-500">
                            {new Date(approval.created_at).toLocaleString()}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                          Version ID: {approval.post_version_id}
                        </p>
                        {approval.comment && (
                          <p className="mt-2 text-slate-700">
                            {approval.comment}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
