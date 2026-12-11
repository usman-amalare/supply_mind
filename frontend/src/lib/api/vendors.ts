import { apiRequest } from "./client";
import type {
  ListParams,
  Page,
  VendorCreate,
  VendorDeliveryPerformance,
  VendorUpdate,
  VendorView,
} from "./types";

function qs(params: ListParams = {}): string {
  const sp = new URLSearchParams();
  if (params.page) sp.set("page", String(params.page));
  if (params.page_size) sp.set("page_size", String(params.page_size));
  if (params.q) sp.set("q", params.q);
  if (params.include_archived) sp.set("include_archived", "true");
  const s = sp.toString();
  return s ? `?${s}` : "";
}

export async function listVendors(params?: ListParams): Promise<Page<VendorView>> {
  return apiRequest(`/api/v1/vendors${qs(params)}`, { method: "GET", csrf: false });
}

export async function getVendor(vendorId: string): Promise<VendorView> {
  return apiRequest(`/api/v1/vendors/${vendorId}`, { method: "GET", csrf: false });
}

export async function createVendor(body: VendorCreate): Promise<VendorView> {
  return apiRequest("/api/v1/vendors", { method: "POST", body, csrf: true });
}

export async function updateVendor(vendorId: string, body: VendorUpdate): Promise<VendorView> {
  return apiRequest(`/api/v1/vendors/${vendorId}`, { method: "PATCH", body, csrf: true });
}

export async function archiveVendor(vendorId: string): Promise<VendorView> {
  return apiRequest(`/api/v1/vendors/${vendorId}/archive`, { method: "POST", csrf: true });
}

export async function getVendorDeliveryPerformance(
  vendorId: string,
): Promise<VendorDeliveryPerformance> {
  return apiRequest(`/api/v1/vendors/${vendorId}/delivery-performance`, {
    method: "GET",
    csrf: false,
  });
}
