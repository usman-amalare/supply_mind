import { apiRequest } from "./client";
import type { Page, SalesCoverageView, SalesImportView } from "./types";

export async function uploadSalesImport(args: {
  file: File;
  date_format?: "iso";
  duplicate_policy?: "skip" | "replace" | "reject";
  deduct_from_stock?: boolean;
}): Promise<SalesImportView> {
  const form = new FormData();
  form.append("file", args.file);
  if (args.date_format) form.append("date_format", args.date_format);
  if (args.duplicate_policy) form.append("duplicate_policy", args.duplicate_policy);
  if (args.deduct_from_stock !== undefined) {
    form.append("deduct_from_stock", args.deduct_from_stock ? "true" : "false");
  }
  return apiRequest("/api/v1/sales-imports", { method: "POST", body: form, csrf: true });
}

export async function listSalesImports(params?: {
  page?: number;
  page_size?: number;
}): Promise<Page<SalesImportView>> {
  const sp = new URLSearchParams();
  if (params?.page) sp.set("page", String(params.page));
  if (params?.page_size) sp.set("page_size", String(params.page_size));
  const q = sp.toString();
  return apiRequest(`/api/v1/sales-imports${q ? `?${q}` : ""}`, { method: "GET", csrf: false });
}

export async function getSalesImport(importId: string): Promise<SalesImportView> {
  return apiRequest(`/api/v1/sales-imports/${importId}`, { method: "GET", csrf: false });
}

export async function commitSalesImport(importId: string): Promise<SalesImportView> {
  return apiRequest(`/api/v1/sales-imports/${importId}/commit`, { method: "POST", csrf: true });
}

export async function getSalesCoverage(productId: string): Promise<SalesCoverageView> {
  return apiRequest(`/api/v1/products/${productId}/sales-coverage`, {
    method: "GET",
    csrf: false,
  });
}
