import type {
  ApprovalRequest,
  ApprovalResponse,
  Business,
  DemoUser,
  GenerateRequest,
  GenerateResponse,
  HealthResponse,
  PostEditRequest,
  PostResponse,
  PostVersion,
  PublishJob,
  PublishJobHistory,
  PublishRequest,
  ScheduleRequest,
} from "../types/api";

const API_URL = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  public readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        Accept: "application/json",
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new ApiError(
      "Unable to reach the PostGate API. Check your connection and try again.",
      0,
    );
  }

  const data: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const detail =
      typeof data === "object" &&
      data !== null &&
      "detail" in data &&
      typeof data.detail === "string"
        ? data.detail
        : `Request failed with HTTP ${response.status}`;

    throw new ApiError(detail, response.status);
  }

  return data as T;
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),

  demoLogin: () =>
    request<DemoUser>("/api/auth/demo", {
      method: "POST",
    }),

  businesses: () => request<Business[]>("/api/businesses"),

  posts: () => request<PostResponse[]>("/api/posts"),

  postVersions: (postId: string) =>
    request<PostVersion[]>(
      `/api/posts/${encodeURIComponent(postId)}/versions`,
    ),

  publishingJobs: (postId: string) =>
    request<PublishJobHistory[]>(
      `/api/posts/${encodeURIComponent(postId)}/publishing-jobs`,
    ),
  postApprovals: (postId: string) =>
    request<ApprovalResponse[]>(
      `/api/posts/${encodeURIComponent(postId)}/approvals`,
    ),

  generate: (payload: GenerateRequest) =>
    request<GenerateResponse>("/api/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  editVersion: (postId: string, payload: PostEditRequest) =>
    request<PostVersion>(
      `/api/posts/${encodeURIComponent(postId)}/versions`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),

  regenerate: (postId: string, payload: GenerateRequest) =>
    request<PostVersion>(
      `/api/posts/${encodeURIComponent(postId)}/versions/regenerate`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),

  decideApproval: (payload: ApprovalRequest) =>
    request<ApprovalResponse>("/api/approvals", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  publishNow: (payload: PublishRequest) =>
    request<PublishJob[]>("/api/publish", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  schedulePublish: (payload: ScheduleRequest) =>
    request<PublishJob[]>("/api/publish/schedule", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
