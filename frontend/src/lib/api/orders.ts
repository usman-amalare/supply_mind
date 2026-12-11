import { apiRequest } from "./client";
import type { OrderCreate, OrderReceiptRequest, OrderView, Page } from "./types";

export async function listOrders(params?: {
  page?: number;
  page_size?: number;
  vendor_id?: string;
  status?: string;
}): Promise<Page<OrderView>> {
  const sp = new URLSearchParams();
  if (params?.page) sp.set("page", String(params.page));
  if (params?.page_size) sp.set("page_size", String(params.page_size));
  if (params?.vendor_id) sp.set("vendor_id", params.vendor_id);
  if (params?.status) sp.set("status", params.status);
  const q = sp.toString();
  return apiRequest(`/api/v1/orders${q ? `?${q}` : ""}`, { method: "GET", csrf: false });
}

export async function getOrder(orderId: string): Promise<OrderView> {
  return apiRequest(`/api/v1/orders/${orderId}`, { method: "GET", csrf: false });
}

export async function createOrder(body: OrderCreate): Promise<OrderView> {
  return apiRequest("/api/v1/orders", { method: "POST", body, csrf: true });
}

export async function createReceipt(orderId: string, body: OrderReceiptRequest): Promise<OrderView> {
  return apiRequest(`/api/v1/orders/${orderId}/receipts`, { method: "POST", body, csrf: true });
}

export async function cancelOrder(orderId: string): Promise<OrderView> {
  return apiRequest(`/api/v1/orders/${orderId}/cancel`, { method: "POST", csrf: true });
}
