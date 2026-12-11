import { apiRequest } from "./client";
import type { ExplanationGenerateResponse, ExplanationView } from "./types";

export async function getProductExplanation(
  productId: string,
): Promise<ExplanationView | ExplanationGenerateResponse> {
  return apiRequest(`/api/v1/products/${productId}/explanation`, {
    method: "GET",
    csrf: false,
  });
}

export async function generateProductExplanation(
  productId: string,
): Promise<ExplanationGenerateResponse> {
  return apiRequest(`/api/v1/products/${productId}/explanation/generate`, {
    method: "POST",
    csrf: true,
  });
}

export async function generateSnapshotExplanation(
  snapshotId: string,
): Promise<ExplanationGenerateResponse> {
  return apiRequest(`/api/v1/risk-snapshots/${snapshotId}/explanation/generate`, {
    method: "POST",
    csrf: true,
  });
}
