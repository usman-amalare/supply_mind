import { apiRequest } from "./client";
import type { AiUsageView, AuditLogView, Page } from "./types";

export async function listAuditLogs(params?: {
  page?: number;
  page_size?: number;
}): Promise<Page<AuditLogView>> {
  const sp = new URLSearchParams();
  if (params?.page) sp.set("page", String(params.page));
  if (params?.page_size) sp.set("page_size", String(params.page_size));
  const q = sp.toString();
  return apiRequest(`/api/v1/audit-logs${q ? `?${q}` : ""}`, { method: "GET", csrf: false });
}

export async function getAiUsage(): Promise<AiUsageView> {
  return apiRequest("/api/v1/ai-usage", { method: "GET", csrf: false });
}
