import { adminApiClient } from "../adminApiClient";
import {
  AdminOrderSummary,
  AdminOrderDetail,
  AdminCourier,
  AdminReturnRequest,
} from "@ec/types";

export interface AdminOrderListResponse {
  count: number;
  results: AdminOrderSummary[];
}

export interface OrderStatusUpdatePayload {
  status?: string;
  payment_status?: string;
  notes?: string;
}

export async function fetchAdminOrders(params?: {
  status?: string;
  payment_status?: string;
  search?: string;
  limit?: number;
  offset?: number;
}): Promise<AdminOrderListResponse> {
  const query = new URLSearchParams();
  if (params?.status && params.status !== "ALL") query.set("status", params.status);
  if (params?.payment_status && params.payment_status !== "ALL") {
    query.set("payment_status", params.payment_status);
  }
  if (params?.search) query.set("search", params.search);
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));

  const qs = query.toString();
  return adminApiClient<AdminOrderListResponse>(`/orders/admin/${qs ? `?${qs}` : ""}`);
}

export async function fetchAdminOrderDetail(orderNumber: string): Promise<AdminOrderDetail> {
  return adminApiClient<AdminOrderDetail>(`/orders/admin/${orderNumber}/`);
}

export async function updateAdminOrderStatus(
  orderNumber: string,
  payload: OrderStatusUpdatePayload
): Promise<AdminOrderDetail> {
  return adminApiClient<AdminOrderDetail>(`/orders/admin/${orderNumber}/status/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function fetchAdminCouriers(): Promise<{
  count: number;
  results: AdminCourier[];
}> {
  return adminApiClient<{ count: number; results: AdminCourier[] }>("/orders/admin/couriers/");
}

export async function assignOrderToCourier(payload: {
  order_number: string;
  courier_id: string;
}): Promise<{ order: AdminOrderDetail; courier: AdminCourier }> {
  return adminApiClient<{ order: AdminOrderDetail; courier: AdminCourier }>(
    "/orders/admin/dispatch/assign/",
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function fetchAdminReturns(
  statusFilter = "ALL"
): Promise<{ count: number; results: AdminReturnRequest[] }> {
  const qs = statusFilter && statusFilter !== "ALL" ? `?status=${encodeURIComponent(statusFilter)}` : "";
  return adminApiClient<{ count: number; results: AdminReturnRequest[] }>(
    `/orders/admin/returns/${qs}`
  );
}

export async function updateAdminReturn(
  returnId: string,
  payload: { status: AdminReturnRequest["status"]; admin_notes?: string }
): Promise<AdminReturnRequest> {
  return adminApiClient<AdminReturnRequest>(`/orders/admin/returns/${returnId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function recheckOrderBakongPayment(orderId: string): Promise<{
  status: string;
  message?: string;
  payment?: Record<string, unknown>;
}> {
  const payment = await adminApiClient<{ id: string; status: string; payment_method?: string }>(
    `/payments/order/${orderId}/`
  );
  return adminApiClient<{ status: string; message?: string; payment?: Record<string, unknown> }>(
    `/payments/${payment.id}/verify/`,
    {
      method: "POST",
      body: JSON.stringify({}),
    }
  );
}
