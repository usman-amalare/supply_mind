import { apiRequest } from "./client";
import type {
  Page,
  ProductStockSummary,
  StockAdjustmentCreate,
  StockAdjustmentView,
} from "./types";

export async function getStockSummary(productId: string): Promise<ProductStockSummary> {
  return apiRequest(`/api/v1/products/${productId}/stock`, { method: "GET", csrf: false });
}

export async function listStockAdjustments(
  productId: string,
  params?: { page?: number; page_size?: number; reason?: string },
): Promise<Page<StockAdjustmentView>> {
  const sp = new URLSearchParams();
  if (params?.page) sp.set("page", String(params.page));
  if (params?.page_size) sp.set("page_size", String(params.page_size));
  if (params?.reason) sp.set("reason", params.reason);
  const q = sp.toString();
  return apiRequest(`/api/v1/products/${productId}/stock-adjustments${q ? `?${q}` : ""}`, {
    method: "GET",
    csrf: false,
  });
}

export async function createStockAdjustment(
  productId: string,
  body: StockAdjustmentCreate,
): Promise<StockAdjustmentView> {
  return apiRequest(`/api/v1/products/${productId}/stock-adjustments`, {
    method: "POST",
    body,
    csrf: true,
  });
}
