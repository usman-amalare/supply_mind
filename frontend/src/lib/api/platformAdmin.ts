import { apiRequest } from "./client";
import { setCsrfToken } from "./csrf";

export type PlatformAdminMe = {
  user_id: string;
  email: string;
  permissions: string[];
};

export type PlatformOverview = {
  workspaces_total: number;
  workspaces_active: number;
  workspaces_suspended: number;
  users_total: number;
  users_active: number;
  users_inactive: number;
  products_total: number | null;
  open_alerts_total: number | null;
  ai_period_start: string | null;
  ai_requests: number | null;
  ai_prompt_tokens: number | null;
  ai_completion_tokens: number | null;
  ai_estimated_cost: string | null;
  ai_blocked_requests: number | null;
  jobs_pending: number | null;
  jobs_failed: number | null;
  worker_heartbeat_status: "ok" | "stale" | "unavailable";
  worker_last_seen_at: string | null;
  generated_at: string;
};

export type PlatformWorkspaceListItem = {
  id: string;
  name: string;
  industry: string | null;
  size_band: string | null;
  currency: string;
  timezone: string;
  onboarding_step: string;
  onboarding_completed_at: string | null;
  created_at: string;
  suspended_at: string | null;
  suspended_reason: string | null;
  member_count: number;
  owner_email: string | null;
};

export type PlatformWorkspaceDetail = PlatformWorkspaceListItem & {
  suspended_by_user_id: string | null;
  ai_requests: number | null;
  ai_estimated_cost: string | null;
  ai_period_start: string | null;
};

export type PlatformPage<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
};

export type PlatformUserListItem = {
  id: string;
  email: string;
  is_active: boolean;
  is_platform_admin: boolean;
  email_verified_at: string | null;
  created_at: string;
  membership_count: number;
};

export type PlatformUserDetail = PlatformUserListItem & {
  memberships: {
    workspace_id: string;
    workspace_name: string;
    role: string;
    workspace_suspended: boolean;
  }[];
  active_session_count: number;
};

export type PlatformAiUsageRow = {
  workspace_id: string;
  workspace_name: string;
  period: string;
  requests: number;
  prompt_tokens: number;
  completion_tokens: number;
  estimated_cost: string | null;
  blocked_requests: number;
};

export type PlatformJobSummary = {
  pending: number;
  running: number;
  succeeded: number;
  failed: number;
  cancelled: number;
  retry_exhausted: number;
  abandoned_running: number;
  generated_at: string;
  worker_heartbeat_status: "ok" | "stale" | "unavailable";
  worker_last_seen_at: string | null;
  recent_workers: number;
};

export type PlatformHealth = {
  api: "ok";
  database: "ok" | "error";
  worker_heartbeat_status: "ok" | "stale" | "unavailable";
  worker_last_seen_at: string | null;
  smtp_configured: boolean;
  smtp_enabled: boolean;
  ai_provider: string;
  ai_live_configured: boolean;
  fx_provider: string;
  generated_at: string;
};

export type PlatformAuditItem = {
  id: string;
  workspace_id: string | null;
  actor: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  after: Record<string, unknown> | null;
  created_at: string;
  request_id: string | null;
};

export type PlatformSettingsView = {
  app_env: string;
  ai_provider: string;
  openai_configured: boolean;
  gemini_configured: boolean;
  ai_live_configured: boolean;
  openai_model_set: boolean;
  gemini_model_set: boolean;
  smtp_enabled: boolean;
  smtp_configured: boolean;
  fx_provider: string;
  ops_token_configured: boolean;
};

export async function getPlatformAdminMe(): Promise<PlatformAdminMe> {
  return apiRequest<PlatformAdminMe>("/api/v1/platform-admin/me");
}

/** Rotate CSRF without requiring workspace membership. */
export async function refreshPlatformCsrf(): Promise<string> {
  const result = await apiRequest<{ csrf_token: string }>("/api/v1/platform-admin/csrf");
  setCsrfToken(result.csrf_token);
  return result.csrf_token;
}

export async function platformAdminLogout(): Promise<void> {
  await apiRequest<void>("/api/v1/platform-admin/logout", { method: "POST", csrf: true });
}

export async function getPlatformOverview(): Promise<PlatformOverview> {
  return apiRequest<PlatformOverview>("/api/v1/platform-admin/overview");
}

export async function listPlatformWorkspaces(params?: {
  page?: number;
  page_size?: number;
  q?: string;
  status?: "active" | "suspended";
}): Promise<PlatformPage<PlatformWorkspaceListItem>> {
  const qs = new URLSearchParams();
  if (params?.page) qs.set("page", String(params.page));
  if (params?.page_size) qs.set("page_size", String(params.page_size));
  if (params?.q) qs.set("q", params.q);
  if (params?.status) qs.set("status", params.status);
  const q = qs.toString();
  return apiRequest(`/api/v1/platform-admin/workspaces${q ? `?${q}` : ""}`);
}

export async function getPlatformWorkspace(id: string): Promise<PlatformWorkspaceDetail> {
  return apiRequest(`/api/v1/platform-admin/workspaces/${id}`);
}

export async function suspendPlatformWorkspace(
  id: string,
  reason: string,
): Promise<PlatformWorkspaceDetail> {
  return apiRequest(`/api/v1/platform-admin/workspaces/${id}/suspend`, {
    method: "POST",
    body: { reason },
  });
}

export async function reactivatePlatformWorkspace(
  id: string,
  reason: string,
): Promise<PlatformWorkspaceDetail> {
  return apiRequest(`/api/v1/platform-admin/workspaces/${id}/reactivate`, {
    method: "POST",
    body: { reason },
  });
}

export async function listPlatformUsers(params?: {
  page?: number;
  page_size?: number;
  q?: string;
  active?: boolean;
}): Promise<PlatformPage<PlatformUserListItem>> {
  const qs = new URLSearchParams();
  if (params?.page) qs.set("page", String(params.page));
  if (params?.page_size) qs.set("page_size", String(params.page_size));
  if (params?.q) qs.set("q", params.q);
  if (params?.active !== undefined) qs.set("active", String(params.active));
  const q = qs.toString();
  return apiRequest(`/api/v1/platform-admin/users${q ? `?${q}` : ""}`);
}

export async function getPlatformUser(id: string): Promise<PlatformUserDetail> {
  return apiRequest(`/api/v1/platform-admin/users/${id}`);
}

export async function suspendPlatformUser(id: string, reason: string): Promise<PlatformUserDetail> {
  return apiRequest(`/api/v1/platform-admin/users/${id}/suspend`, {
    method: "POST",
    body: { reason },
  });
}

export async function reactivatePlatformUser(
  id: string,
  reason: string,
): Promise<PlatformUserDetail> {
  return apiRequest(`/api/v1/platform-admin/users/${id}/reactivate`, {
    method: "POST",
    body: { reason },
  });
}

export async function revokePlatformUserSessions(
  id: string,
  reason: string,
): Promise<PlatformUserDetail> {
  return apiRequest(`/api/v1/platform-admin/users/${id}/revoke-sessions`, {
    method: "POST",
    body: { reason },
  });
}

export async function listPlatformAiUsage(params?: {
  page?: number;
  page_size?: number;
  period?: string;
  workspace_id?: string;
}): Promise<PlatformPage<PlatformAiUsageRow> & { period_filter: string | null }> {
  const qs = new URLSearchParams();
  if (params?.page) qs.set("page", String(params.page));
  if (params?.page_size) qs.set("page_size", String(params.page_size));
  if (params?.period) qs.set("period", params.period);
  if (params?.workspace_id) qs.set("workspace_id", params.workspace_id);
  const q = qs.toString();
  return apiRequest(`/api/v1/platform-admin/ai-usage${q ? `?${q}` : ""}`);
}

export async function getPlatformJobsSummary(): Promise<PlatformJobSummary> {
  return apiRequest("/api/v1/platform-admin/jobs/summary");
}

export async function getPlatformHealth(): Promise<PlatformHealth> {
  return apiRequest("/api/v1/platform-admin/health");
}

export async function listPlatformAuditLogs(params?: {
  page?: number;
  page_size?: number;
  action?: string;
  entity_type?: string;
}): Promise<PlatformPage<PlatformAuditItem>> {
  const qs = new URLSearchParams();
  if (params?.page) qs.set("page", String(params.page));
  if (params?.page_size) qs.set("page_size", String(params.page_size));
  if (params?.action) qs.set("action", params.action);
  if (params?.entity_type) qs.set("entity_type", params.entity_type);
  const q = qs.toString();
  return apiRequest(`/api/v1/platform-admin/audit-logs${q ? `?${q}` : ""}`);
}

export async function getPlatformSettings(): Promise<PlatformSettingsView> {
  return apiRequest("/api/v1/platform-admin/settings");
}
