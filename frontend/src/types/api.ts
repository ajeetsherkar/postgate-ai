export type DemoUser = {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
};

export type HealthResponse = {
  status: string;
  application: string;
  version: string;
};

export type Platform = "facebook" | "instagram";
export type ApprovalStatus = "approved" | "rejected";

export type Business = {
  id: string;
  owner_id: string;
  name: string;
  industry: string;
  description: string | null;
  target_audience: string | null;
  brand_tone: string;
  created_at: string;
};

export type ClaimWarning = {
  claim: string;
  reason: string;
  severity: "low" | "medium" | "high";
  supported_by_verified_fact: boolean;
};

export type ClaimCheck = {
  status: "passed" | "flagged";
  warnings: ClaimWarning[];
  rewrite_attempted: boolean;
  checker: string;
  checked_at: string;
};

export type GeneratedContent = {
  caption: string;
  hashtags: string[];
  call_to_action: string | null;
  claim_warnings: ClaimWarning[];
  requires_human_review: boolean;
  validation_passed: boolean;
};

export type GenerateRequest = {
  business_id: string;
  topic: string;
  objective: string;
  platforms: Platform[];
  additional_context?: string | null;
};

export type GenerateResponse = {
  post_id: string;
  version_id: string;
  version_number: number;
  content: GeneratedContent;
  status: string;
};

export type PostEditRequest = {
  caption: string;
  hashtags: string[];
  call_to_action: string | null;
  platforms: Platform[];
};

export type PostVersion = {
  id: string;
  post_id: string;
  version_number: number;
  caption: string;
  hashtags: string[];
  call_to_action: string | null;
  platforms: Platform[];
  claim_check: ClaimCheck;
  created_at: string;
};

export type ApprovalRequest = {
  post_version_id: string;
  status: ApprovalStatus;
  comment?: string | null;
};

export type ApprovalResponse = {
  id: string;
  post_version_id: string;
  reviewer_id: string;
  status: ApprovalStatus;
  comment: string | null;
  created_at: string;
};

export type PublishRequest = {
  post_version_id: string;
  platforms: Platform[];
};

export type ScheduleRequest = PublishRequest & {
  scheduled_at: string;
};

export type PublishJob = {
  id: string;
  post_version_id: string;
  platform: Platform;
  status: string;
  scheduled_at: string | null;
  next_run_at: string | null;
  attempts: number;
  external_post_id: string | null;
  last_error: string | null;
  created_at: string;
};

export type PostResponse = {
  id: string;
  business_id: string;
  status: string;
  created_at: string;
  updated_at: string;
};


export type JobAttemptHistory = {
  id: string;
  attempt_number: number;
  status: string;
  started_at: string;
  finished_at: string | null;
  error_message: string | null;
};

export type PublishJobHistory = PublishJob & {
  attempts_log: JobAttemptHistory[];
};
