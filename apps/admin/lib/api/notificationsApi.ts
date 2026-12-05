import { adminApiClient } from "@/lib/adminApiClient";

export interface AdminNotification {
  id: string;
  order_id?: string | null;
  order_number?: string;
  channel: string;
  event_type?: string;
  subject: string;
  message: string;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
  metadata?: {
    customer_name?: string;
    customer_phone?: string;
    city_province?: string;
    total_usd?: string;
    payment_method?: string;
    payment_status?: string;
    item_count?: number;
  };
}

export interface NotificationListResponse {
  count: number;
  results: AdminNotification[];
}

export async function fetchAdminNotifications(
  unreadOnly = false
): Promise<NotificationListResponse> {
  const data = await adminApiClient<NotificationListResponse | AdminNotification[]>(
    "/notifications/",
    {
      params: {
        channel: "ADMIN_IN_APP",
        unread_only: unreadOnly ? "true" : undefined,
      },
    }
  );
  if (Array.isArray(data)) {
    return { count: data.length, results: data };
  }
  return data;
}

export async function fetchUnreadNotificationCount(): Promise<number> {
  const data = await adminApiClient<{ unread_count: number }>(
    "/notifications/unread-count/",
    { params: { channel: "ADMIN_IN_APP" } }
  );
  return data.unread_count ?? 0;
}

export async function markNotificationRead(id: string): Promise<AdminNotification> {
  return adminApiClient<AdminNotification>(`/notifications/${id}/read/`, {
    method: "PATCH",
  });
}

export async function markAllNotificationsRead(): Promise<{ updated: number }> {
  return adminApiClient<{ updated: number }>("/notifications/mark-all-read/", {
    method: "POST",
    body: JSON.stringify({ channel: "ADMIN_IN_APP" }),
  });
}
