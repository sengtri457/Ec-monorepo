import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";

vi.mock("@/lib/api/notificationsApi", () => ({
  fetchAdminNotifications: vi.fn(),
  markNotificationRead: vi.fn(),
  markAllNotificationsRead: vi.fn(),
}));

import {
  fetchAdminNotifications,
  markNotificationRead,
  markAllNotificationsRead,
} from "@/lib/api/notificationsApi";
import NotificationBell from "@/components/NotificationBell";

const mockFetch = vi.mocked(fetchAdminNotifications);
const mockMarkRead = vi.mocked(markNotificationRead);
const mockMarkAll = vi.mocked(markAllNotificationsRead);

describe("NotificationBell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders unread badge, lists order alerts, and marks item read on click", async () => {
    mockFetch.mockResolvedValue({
      count: 1,
      results: [
        {
          id: "notif-1",
          order_id: "ord-uuid-1",
          order_number: "CLO-20261205-AB12CD",
          channel: "ADMIN_IN_APP",
          event_type: "NEW_ORDER_COD",
          subject: "New COD Order — CLO-20261205-AB12CD",
          message: "Sophea ordered 2 items ($56.00).",
          is_read: false,
          created_at: new Date().toISOString(),
          metadata: { customer_name: "Sophea", total_usd: "56.00", payment_method: "COD" },
        },
      ],
    });
    mockMarkRead.mockResolvedValueOnce({
      id: "notif-1",
      order_number: "CLO-20261205-AB12CD",
      channel: "ADMIN_IN_APP",
      subject: "New COD Order — CLO-20261205-AB12CD",
      message: "Sophea ordered 2 items ($56.00).",
      is_read: true,
      created_at: new Date().toISOString(),
    });

    render(<NotificationBell />);

    await waitFor(() => {
      expect(screen.getByText("1")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /view notifications/i }));
    const orderLink = await screen.findByRole("link", { name: /CLO-20261205-AB12CD/i });
    expect(orderLink.getAttribute("href")).toBe("/orders/CLO-20261205-AB12CD");

    fireEvent.click(orderLink);
    await waitFor(() => {
      expect(mockMarkRead).toHaveBeenCalledWith("notif-1");
    });
  });

  it("marks all notifications read and clears unread badge", async () => {
    mockFetch.mockResolvedValue({
      count: 2,
      results: [
        {
          id: "notif-1",
          order_number: "CLO-20261205-001",
          channel: "ADMIN_IN_APP",
          event_type: "ORDER_PAID",
          subject: "Order Paid (KHQR) — CLO-20261205-001",
          message: "Paid $40.00",
          is_read: false,
          created_at: new Date().toISOString(),
        },
        {
          id: "notif-2",
          order_number: "CLO-20261205-002",
          channel: "ADMIN_IN_APP",
          event_type: "NEW_ORDER_COD",
          subject: "New COD Order — CLO-20261205-002",
          message: "COD $25.00",
          is_read: false,
          created_at: new Date().toISOString(),
        },
      ],
    });
    mockMarkAll.mockResolvedValueOnce({ updated: 2 });

    render(<NotificationBell />);
    await waitFor(() => {
      expect(screen.getByText("2")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /view notifications/i }));
    const markAllBtn = await screen.findByRole("button", { name: /mark all read/i });
    fireEvent.click(markAllBtn);

    await waitFor(() => {
      expect(mockMarkAll).toHaveBeenCalledTimes(1);
      expect(screen.queryByTestId("notification-unread-badge")).toBeNull();
    });
  });

  it("shows empty state and no badge when there are zero alerts", async () => {
    mockFetch.mockResolvedValue({ count: 0, results: [] });

    render(<NotificationBell />);
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalled();
    });
    expect(screen.queryByTestId("notification-unread-badge")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /view notifications/i }));
    expect(await screen.findByText(/no new order alerts yet/i)).toBeTruthy();
  });
});
