import { apiRequest } from "./client";
import type {
  ListParams,
  Page,
  ProductCreate,
  ProductUpdate,
  ProductVendorView,
  ProductView,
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

export async function listProducts(params?: ListParams): Promise<Page<ProductView>> {
  return apiRequest(`/api/v1/products${qs(params)}`, { method: "GET", csrf: false });
}

export async function getProduct(productId: string): Promise<ProductView> {
  return apiRequest(`/api/v1/products/${productId}`, { method: "GET", csrf: false });
}

export async function createProduct(body: ProductCreate): Promise<ProductView> {
  return apiRequest("/api/v1/products", { method: "POST", body, csrf: true });
}

export async function updateProduct(productId: string, body: ProductUpdate): Promise<ProductView> {
  return apiRequest(`/api/v1/products/${productId}`, { method: "PATCH", body, csrf: true });
}

export async function archiveProduct(productId: string): Promise<ProductView> {
  return apiRequest(`/api/v1/products/${productId}/archive`, { method: "POST", csrf: true });
}

export async function listProductVendors(productId: string): Promise<ProductVendorView[]> {
  return apiRequest(`/api/v1/products/${productId}/vendors`, { method: "GET", csrf: false });
}

export async function setProductVendor(
  productId: string,
  role: "primary" | "backup",
  vendorId: string,
): Promise<ProductVendorView> {
  return apiRequest(`/api/v1/products/${productId}/vendors/${role}`, {
    method: "PUT",
    body: { vendor_id: vendorId },
    csrf: true,
  });
}

export async function clearProductVendor(
  productId: string,
  role: "primary" | "backup",
): Promise<void> {
  await apiRequest(`/api/v1/products/${productId}/vendors/${role}`, {
    method: "DELETE",
    csrf: true,
  });
}
