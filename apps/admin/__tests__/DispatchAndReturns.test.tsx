import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";

const mockFetchAdminCouriers = vi.fn();
const mockFetchAdminOrders = vi.fn();
const mockAssignOrderToCourier = vi.fn();
const mockFetchAdminReturns = vi.fn();
const mockUpdateAdminReturn = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(""),
}));

vi.mock("next/dynamic", () => ({
  default: () => {
    const StubMap = () => <div data-testid="fleet-dispatch-map" />;
    return StubMap;
  },
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    [key: string]: unknown;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("@/lib/api/ordersApi", () => ({
  fetchAdminCouriers: (...args: unknown[]) => mockFetchAdminCouriers(...args),
  fetchAdminOrders: (...args: unknown[]) => mockFetchAdminOrders(...args),
  assignOrderToCourier: (...args: unknown[]) => mockAssignOrderToCourier(...args),
  updateAdminOrderStatus: vi.fn(),
  fetchAdminReturns: (...args: unknown[]) => mockFetchAdminReturns(...args),
  updateAdminReturn: (...args: unknown[]) => mockUpdateAdminReturn(...args),
}));

import DispatchPage from "@/app/dispatch/page";
import AdminReturnsPage from "@/app/returns/page";

describe("Persistent Courier Dispatch & Returns RMA Queue (Task 105)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("DispatchPage loads live DB couriers without hardcoded ORD-9821 mock data and loads PENDING/CONFIRMED/PROCESSING orders", async () => {
    mockFetchAdminCouriers.mockResolvedValue({
      count: 1,
      results: [
        {
          id: "cour-uuid-1",
          courier_code: "CR-501",
          name: "Rithy Sok",
          phone: "+855 12 999 501",
          vehicle_type: "SCOOTER",
          plate_number: "1Z-5501",
          current_lat: "11.576100",
          current_lng: "104.898800",
          battery_percent: 91,
          is_active: true,
          active_shipment_count: 0,
        },
      ],
    });
    mockFetchAdminOrders.mockImplementation(async (params?: { status?: string }) => {
      if (params?.status === "CONFIRMED") {
        return {
          count: 1,
          results: [
            {
              id: "ord-uuid-1",
              order_number: "CLO-REAL-100",
              customer_name: "Dara",
              city_province: "Phnom Penh",
              total_usd: 45,
              status: "CONFIRMED",
              payment_status: "PAID",
            },
          ],
        };
      }
      if (params?.status === "PENDING") {
        return {
          count: 1,
          results: [
            {
              id: "ord-uuid-2",
              order_number: "CLO-COD-PENDING",
              customer_name: "Bopha",
              city_province: "Siem Reap",
              total_usd: 30,
              status: "PENDING",
              payment_status: "UNPAID",
            },
          ],
        };
      }
      return { count: 0, results: [] };
    });

    render(<DispatchPage />);

    await waitFor(() => {
      expect(screen.getByText("CR-501")).toBeTruthy();
      expect(screen.getByText("Rithy Sok")).toBeTruthy();
    });

    expect(mockFetchAdminCouriers).toHaveBeenCalled();
    expect(mockFetchAdminOrders).toHaveBeenCalledWith(expect.objectContaining({ status: "CONFIRMED" }));
    expect(mockFetchAdminOrders).toHaveBeenCalledWith(expect.objectContaining({ status: "PROCESSING" }));
    expect(mockFetchAdminOrders).toHaveBeenCalledWith(expect.objectContaining({ status: "PENDING" }));
    expect(screen.queryByText("ORD-9821")).toBeNull();
    expect(screen.queryByText("ORD-9818")).toBeNull();
  });

  it("AdminReturnsPage lists RMA requests and triggers updateAdminReturn REFUNDED", async () => {
    mockFetchAdminReturns.mockResolvedValue({
      count: 1,
      results: [
        {
          id: "rma-uuid-1",
          order: "ord-uuid-9",
          order_number: "CLO-RET-900",
          customer_name: "Sreyneath",
          customer_email: "srey@example.com",
          reason: "Size M slightly small",
          status: "RECEIVED",
          refund_amount_usd: "65.00",
          admin_notes: "",
          created_at: "2026-12-07T08:00:00Z",
          updated_at: "2026-12-07T08:30:00Z",
        },
      ],
    });
    mockUpdateAdminReturn.mockResolvedValue({
      id: "rma-uuid-1",
      status: "REFUNDED",
    });

    render(<AdminReturnsPage />);

    await waitFor(() => {
      expect(screen.getByText("CLO-RET-900")).toBeTruthy();
      expect(screen.getByText(/Size M slightly small/)).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /Issue Refund & Restock/i }));

    await waitFor(() => {
      expect(mockUpdateAdminReturn).toHaveBeenCalledWith("rma-uuid-1", { status: "REFUNDED" });
    });
  });
});
