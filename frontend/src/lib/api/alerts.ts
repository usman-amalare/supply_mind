import { apiRequest } from "./client";
import type { AlertView, Page } from "./types";

export async function listAlerts(params?: {
  page?: number;
  page_size?: number;
  status?: string;
  product_id?: string;
  alert_type?: string;
}): Promise<Page<AlertView>> {
  const sp = new URLSearchParams();
  if (params?.page) sp.set("page", String(params.page));
  if (params?.page_size) sp.set("page_size", String(params.page_size));
  if (params?.status) sp.set("status", params.status);
  if (params?.product_id) sp.set("product_id", params.product_id);
  if (params?.alert_type) sp.set("alert_type", params.alert_type);
  const q = sp.toString();
  return apiRequest(`/api/v1/alerts${q ? `?${q}` : ""}`, { method: "GET", csrf: false });
}

export async function getAlert(alertId: string): Promise<AlertView> {
  return apiRequest(`/api/v1/alerts/${alertId}`, { method: "GET", csrf: false });
}

export async function acknowledgeAlert(alertId: string): Promise<AlertView> {
  return apiRequest(`/api/v1/alerts/${alertId}/acknowledge`, { method: "POST", csrf: true });
}

export async function resolveAlert(alertId: string): Promise<AlertView> {
  return apiRequest(`/api/v1/alerts/${alertId}/resolve`, { method: "POST", csrf: true });
}
