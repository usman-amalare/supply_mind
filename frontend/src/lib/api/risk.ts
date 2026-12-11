import { apiRequest } from "./client";
import type { Page, RiskRecalculateResponse, RiskSnapshotView } from "./types";

export async function listRiskSnapshots(params?: {
  page?: number;
  page_size?: number;
}): Promise<Page<RiskSnapshotView>> {
  const sp = new URLSearchParams();
  if (params?.page) sp.set("page", String(params.page));
  if (params?.page_size) sp.set("page_size", String(params.page_size));
  const q = sp.toString();
  return apiRequest(`/api/v1/risk-snapshots${q ? `?${q}` : ""}`, { method: "GET", csrf: false });
}

export async function getProductRisk(productId: string): Promise<RiskSnapshotView> {
  return apiRequest(`/api/v1/products/${productId}/risk`, { method: "GET", csrf: false });
}

export async function listProductRiskHistory(
  productId: string,
  params?: { page?: number; page_size?: number },
): Promise<Page<RiskSnapshotView>> {
  const sp = new URLSearchParams();
  if (params?.page) sp.set("page", String(params.page));
  if (params?.page_size) sp.set("page_size", String(params.page_size));
  const q = sp.toString();
  return apiRequest(`/api/v1/products/${productId}/risk/history${q ? `?${q}` : ""}`, {
    method: "GET",
    csrf: false,
  });
}

export async function recalculateProductRisk(
  productId: string,
): Promise<RiskRecalculateResponse> {
  return apiRequest(`/api/v1/products/${productId}/risk/recalculate`, {
    method: "POST",
    csrf: true,
  });
}
