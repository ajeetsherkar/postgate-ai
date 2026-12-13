import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Globe,
  Camera,
  LoaderCircle,
  Sparkles,
  WandSparkles,
} from "lucide-react";
import { ApiError, api } from "../lib/api";
import type {
  GenerateRequest,
  GenerateResponse,
  Platform,
} from "../types/api";

const objectives = [
  "Engagement",
  "Brand awareness",
  "Drive sales",
  "Educate audience",
  "Promote an offer",
];

export default function CreatePage() {
  const [businessId, setBusinessId] = useState("");
  const [topic, setTopic] = useState("");
  const [objective, setObjective] = useState("Engagement");
  const [additionalContext, setAdditionalContext] = useState("");
  const [platforms, setPlatforms] = useState<Platform[]>(["instagram"]);
  const [generated, setGenerated] = useState<GenerateResponse | null>(null);

  const businessesQuery = useQuery({
    queryKey: ["businesses"],
    queryFn: api.businesses,
  });

  const generateMutation = useMutation({
    mutationFn: (payload: GenerateRequest) => api.generate(payload),
    onSuccess: (result) => setGenerated(result),
  });

  const businesses = businessesQuery.data ?? [];
  const selectedBusiness =
    businesses.find((business) => business.id === businessId) ?? null;

  function togglePlatform(platform: Platform) {
    setPlatforms((current) =>
      current.includes(platform)
        ? current.filter((item) => item !== platform)
        : current.length < 2
          ? [...current, platform]
          : current,
    );
  }

  function handleGenerate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setGenerated(null);

    generateMutation.mutate({
      business_id: businessId,
      topic: topic.trim(),
      objective,
      platforms,
      additional_context: additionalContext.trim() || null,
    });
  }

  const generationError = generateMutation.error;
  const errorMessage =
    generationError instanceof ApiError
      ? generationError.message
      : generationError?.message ?? "Something went wrong. Please try again.";

  return (
    <section className="mx-auto max-w-6xl space-y-8">
      <div>
        <div className="flex items-center gap-3">
          <div className="rounded-2xl bg-indigo-100 p-3 text-indigo-700">
            <Sparkles size={23} />
          </div>
          <div>
            <p className="text-sm font-semibold text-indigo-600">
              CREATE WORKSPACE
            </p>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900">
              Create content
            </h1>
          </div>
        </div>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-600">
          Give PostGate a brief. AI will turn it into platform-ready content,
          check claims, and prepare a draft for human review.
        </p>
      </div>

      <div className="grid gap-7 lg:grid-cols-[1.05fr_0.95fr]">
        <form
          onSubmit={handleGenerate}
          className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Content brief
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Tell us what you want to communicate.
            </p>
          </div>

          <div>
            <label
              htmlFor="business"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Business
            </label>
            <select
              id="business"
              value={businessId}
              onChange={(event) => setBusinessId(event.target.value)}
              disabled={businessesQuery.isLoading || businesses.length === 0}
              required
              className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 disabled:bg-slate-100"
            >
              <option value="">
                {businessesQuery.isLoading
                  ? "Loading businesses..."
                  : "Select a business"}
              </option>
              {businesses.map((business) => (
                <option key={business.id} value={business.id}>
                  {business.name}
                </option>
              ))}
            </select>

            {businessesQuery.isError && (
              <p className="mt-2 text-sm text-red-600">
                Unable to load businesses. Please refresh and try again.
              </p>
            )}

            {!businessesQuery.isLoading &&
              !businessesQuery.isError &&
              businesses.length === 0 && (
                <p className="mt-2 text-sm text-amber-700">
                  No businesses are available for this demo account.
                </p>
              )}
          </div>

          {selectedBusiness && (
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="text-sm font-semibold text-slate-800">
                {selectedBusiness.industry}
              </p>
              <p className="mt-1 text-sm text-slate-500">
                {selectedBusiness.description ||
                  "Business profile selected."}
              </p>
              <p className="mt-2 text-xs text-slate-500">
                Brand tone: {selectedBusiness.brand_tone}
              </p>
            </div>
          )}

          <div>
            <label
              htmlFor="topic"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              What should the post be about?
            </label>
            <textarea
              id="topic"
              value={topic}
              onChange={(event) => setTopic(event.target.value)}
              required
              minLength={3}
              maxLength={500}
              rows={4}
              placeholder="Example: Introduce our new seasonal coffee menu and invite customers to visit."
              className="w-full resize-y rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none transition placeholder:text-slate-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
            <p className="mt-1 text-right text-xs text-slate-400">
              {topic.length}/500
            </p>
          </div>

          <div>
            <label
              htmlFor="objective"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Content objective
            </label>
            <select
              id="objective"
              value={objective}
              onChange={(event) => setObjective(event.target.value)}
              className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            >
              {objectives.map((item) => (
                <option key={item} value={item.toLowerCase()}>
                  {item}
                </option>
              ))}
            </select>
          </div>

          <div>
            <p className="mb-3 text-sm font-medium text-slate-700">
              Publishing platforms
            </p>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                aria-pressed={platforms.includes("facebook")}
                onClick={() => togglePlatform("facebook")}
                className={`flex items-center justify-center gap-2 rounded-xl border px-4 py-3 text-sm font-medium transition ${
                  platforms.includes("facebook")
                    ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                    : "border-slate-200 text-slate-600 hover:bg-slate-50"
                }`}
              >
                <Globe size={18} />
                Facebook
                {platforms.includes("facebook") && (
                  <CheckCircle2 size={16} />
                )}
              </button>

              <button
                type="button"
                aria-pressed={platforms.includes("instagram")}
                onClick={() => togglePlatform("instagram")}
                className={`flex items-center justify-center gap-2 rounded-xl border px-4 py-3 text-sm font-medium transition ${
                  platforms.includes("instagram")
                    ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                    : "border-slate-200 text-slate-600 hover:bg-slate-50"
                }`}
              >
                <Camera size={18} />
                Instagram
                {platforms.includes("instagram") && (
                  <CheckCircle2 size={16} />
                )}
              </button>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Select one or both platforms.
            </p>
          </div>

          <div>
            <label
              htmlFor="context"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Additional context{" "}
              <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <textarea
              id="context"
              value={additionalContext}
              onChange={(event) => setAdditionalContext(event.target.value)}
              maxLength={2000}
              rows={3}
              placeholder="Add campaign details, audience information, offers, or specific instructions."
              className="w-full resize-y rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none transition placeholder:text-slate-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
          </div>

          {generateMutation.isError && (
            <div
              role="alert"
              className="flex gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700"
            >
              <AlertCircle size={19} className="mt-0.5 shrink-0" />
              <div>
                <p className="font-semibold">Generation failed</p>
                <p className="mt-1">{errorMessage}</p>
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={
              !businessId ||
              topic.trim().length < 3 ||
              platforms.length === 0 ||
              generateMutation.isPending
            }
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {generateMutation.isPending ? (
              <>
                <LoaderCircle size={18} className="animate-spin" />
                Generating your content...
              </>
            ) : (
              <>
                <WandSparkles size={18} />
                Generate with AI
              </>
            )}
          </button>

          <p className="text-center text-xs text-slate-400">
            Generated content remains a draft until it passes review and is
            explicitly approved.
          </p>
        </form>

        <div className="space-y-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-sm font-semibold text-slate-900">
                  Generated preview
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Your AI-generated draft will appear here.
                </p>
              </div>
              <div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600">
                <Sparkles size={20} />
              </div>
            </div>

            {!generated && (
              <div className="mt-6 flex min-h-64 flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 px-6 text-center">
                <div className="rounded-full bg-white p-4 text-slate-400 shadow-sm">
                  <WandSparkles size={25} />
                </div>
                <p className="mt-4 font-medium text-slate-700">
                  Your next post starts here
                </p>
                <p className="mt-2 max-w-xs text-sm leading-6 text-slate-500">
                  Complete the brief and generate content to see your draft
                  preview.
                </p>
              </div>
            )}

            {generated && (
              <div className="mt-6 space-y-5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
                    Version {generated.version_number}
                  </span>
                  <span className="rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-800">
                    Draft · Needs review
                  </span>
                  {generated.content.validation_passed ? (
                    <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-medium text-emerald-700">
                      Claim check passed
                    </span>
                  ) : (
                    <span className="rounded-full bg-red-100 px-3 py-1 text-xs font-medium text-red-700">
                      Claim check flagged
                    </span>
                  )}
                </div>

                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Caption
                  </p>
                  <p className="whitespace-pre-wrap text-sm leading-7 text-slate-800">
                    {generated.content.caption}
                  </p>
                </div>

                {generated.content.hashtags.length > 0 && (
                  <div>
                    <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Hashtags
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {generated.content.hashtags.map((tag, index) => (
                        <span
                          key={`${tag}-${index}`}
                          className="rounded-lg bg-indigo-50 px-2.5 py-1.5 text-sm text-indigo-700"
                        >
                          {tag.startsWith("#") ? tag : `#${tag}`}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {generated.content.call_to_action && (
                  <div>
                    <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Call to action
                    </p>
                    <p className="text-sm text-slate-700">
                      {generated.content.call_to_action}
                    </p>
                  </div>
                )}

                {generated.content.claim_warnings.length > 0 && (
                  <div className="space-y-3 rounded-xl border border-amber-200 bg-amber-50 p-4">
                    <p className="flex items-center gap-2 text-sm font-semibold text-amber-900">
                      <AlertCircle size={17} />
                      Claim warnings
                    </p>
                    {generated.content.claim_warnings.map((warning, index) => (
                      <div
                        key={`${warning.claim}-${index}`}
                        className="border-t border-amber-200 pt-3 first:border-0 first:pt-0"
                      >
                        <p className="text-sm font-medium text-amber-900">
                          {warning.claim}
                        </p>
                        <p className="mt-1 text-sm text-amber-800">
                          {warning.reason}
                        </p>
                        <p className="mt-1 text-xs uppercase text-amber-700">
                          Severity: {warning.severity}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-sm font-semibold text-slate-800">
                    Human review required
                  </p>
                  <p className="mt-1 text-sm leading-6 text-slate-600">
                    This draft has been saved. Review the content and resolve
                    any claim warnings before approval and publishing.
                  </p>
                  <p className="mt-2 break-all text-xs text-slate-400">
                    Post ID: {generated.post_id}
                  </p>
                  <p className="break-all text-xs text-slate-400">
                    Version ID: {generated.version_id}
                  </p>
                </div>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-indigo-100 bg-indigo-50 p-5">
            <p className="text-sm font-semibold text-indigo-900">
              <Sparkles size={16} className="mr-2 inline" />
              PostGate approval gate
            </p>
            <p className="mt-2 text-sm leading-6 text-indigo-800">
              AI creates the draft. Claim validation checks it. A human
              reviewer makes the approval decision. Publishing is a separate
              step.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
