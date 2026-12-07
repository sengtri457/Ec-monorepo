import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup, waitFor } from "@testing-library/react";

const mockPush = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush }),
  useSearchParams: () => new URLSearchParams(""),
}));

vi.mock("@/context/AdminAuthContext", () => ({
  useAdminAuth: () => ({
    user: { fullName: "Ops Admin", email: "admin@clothes.ec" },
    logout: vi.fn(),
  }),
}));

vi.mock("@/components/NotificationBell", () => ({
  default: () => <div data-testid="notification-bell" />,
}));

vi.mock("@/lib/adminApiClient", () => ({
  getApiBase: () => "http://localhost:30080/api/v1",
  getStoreUrl: () => "http://localhost:30000",
}));

vi.mock("@/lib/api/ordersApi", () => ({
  fetchAdminOrders: vi.fn().mockResolvedValue({ count: 0, results: [] }),
}));

import { SalesTrajectoryChart } from "@/components/dashboard/SalesTrajectoryChart";
import AdminOrdersQueuePage from "@/app/orders/page";
import { AdminHeader } from "@/components/AdminHeader";

describe("Admin operations controls and real analytics (Task 98)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, status: 200 } as Response)
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    cleanup();
  });

  it("renders real salesSeries totals and honest empty state without hardcoded DATA_7D numbers", () => {
    const { rerender } = render(
      <SalesTrajectoryChart
        salesSeries={{
          "7d": [
            { date: "12/06", revenue: 120, orders: 2 },
            { date: "12/07", revenue: 280, orders: 3 },
          ],
          "30d": [{ date: "12/07", revenue: 400, orders: 5 }],
          "90d": [{ date: "12/07", revenue: 400, orders: 5 }],
        }}
      />
    );

    expect(screen.getByText(/\$400/)).toBeTruthy();
    expect(screen.queryByText(/\$246,000/)).toBeNull();
    expect(screen.queryByText(/Apparel Sales/i)).toBeNull();

    rerender(
      <SalesTrajectoryChart
        salesSeries={{
          "7d": [
            { date: "12/06", revenue: 0, orders: 0 },
            { date: "12/07", revenue: 0, orders: 0 },
          ],
        }}
      />
    );

    expect(screen.getByText(/No paid sales recorded/i)).toBeTruthy();
  });

  it("offers ALL, UNPAID, PAID, and REFUNDED payment filters without PENDING or FAILED", async () => {
    render(<AdminOrdersQueuePage />);

    await waitFor(() => {
      expect(screen.getByRole("combobox")).toBeTruthy();
    });

    const select = screen.getByRole("combobox") as HTMLSelectElement;
    const values = Array.from(select.options).map((o) => o.value);
    expect(values).toEqual(["ALL", "UNPAID", "PAID", "REFUNDED"]);
    expect(values).not.toContain("PENDING");
    expect(values).not.toContain("FAILED");
  });

  it("routes header search to /orders or /inventory and displays emerald dynamic gateway status pill", async () => {
    render(<AdminHeader />);

    const input = screen.getByPlaceholderText(/Search orders, SKU/i);
    fireEvent.change(input, { target: { value: "ORD-2026" } });
    fireEvent.submit(input.closest("form")!);
    expect(mockPush).toHaveBeenCalledWith("/orders?search=ORD-2026");

    fireEvent.change(input, { target: { value: "SKU-LINEN-M" } });
    fireEvent.submit(input.closest("form")!);
    expect(mockPush).toHaveBeenCalledWith("/inventory?search=SKU-LINEN-M");

    await waitFor(() => {
      const statusText = screen.getByText(/Gateway \(localhost:30080\): Connected/i);
      const pill = statusText.closest("div");
      expect(pill?.className).toContain("emerald");
    });
  });
});
