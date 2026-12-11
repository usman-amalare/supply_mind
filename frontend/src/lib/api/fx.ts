import { apiRequest } from "./client";
import type { FxStatusView } from "./types";

export async function getFxStatus(): Promise<FxStatusView> {
  return apiRequest("/api/v1/fx/status", { method: "GET", csrf: false });
}

export async function refreshFx(): Promise<unknown> {
  return apiRequest("/api/v1/fx/refresh", { method: "POST", csrf: true });
}
