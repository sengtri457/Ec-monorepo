import React, { Suspense } from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup, waitFor, act } from "@testing-library/react";

const mockPush = vi.fn();
const mockFetchAdminOrderDetail = vi.fn();
const mockUpdateAdminOrderStatus = vi.fn();
const mockRecheckOrderBakongPayment = vi.fn();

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
  fetchAdminOrderDetail: (...args: unknown[]) => mockFetchAdminOrderDetail(...args),
  updateAdminOrderStatus: (...args: unknown[]) => mockUpdateAdminOrderStatus(...args),
  recheckOrderBakongPayment: (...args: unknown[]) => mockRecheckOrderBakongPayment(...args),
}));

import { SalesTrajectoryChart } from "@/components/dashboard/SalesTrajectoryChart";
import AdminOrdersQueuePage from "@/app/orders/page";
import OrderDetailPage from "@/app/orders/[orderNumber]/page";
import { AdminHeader } from "@/components/AdminHeader";
import type { AdminOrderDetail } from "@ec/types";

const getMockAdminOrderDetail = (
  overrides?: Partial<AdminOrderDetail>
): AdminOrderDetail => ({
  id: "ord-uuid-1",
  orderNumber: "ORD-REF-1",
  order_number: "ORD-REF-1",
  customer: {
    name: "Sokha",
    email: "sokha@example.com",
    phone: "012889900",
    address: "St 310, Phnom Penh",
    cityProvince: "Phnom Penh",
    streetAddress: "St 310",
    shippingMethod: "phnom_penh_express",
    shippingCost: 2.5,
    paymentMethod: "khqr",
  },
  customer_name: "Sokha",
  customer_email: "sokha@example.com",
  customer_phone: "012889900",
  city_province: "Phnom Penh",
  shipping_address: "St 310, Phnom Penh",
  subtotal: 50,
  shippingCost: 2.5,
  tax: 0,
  total: 52.5,
  total_usd: 52.5,
  totalKhr: 215250,
  status: "delivered",
  paymentStatus: "REFUNDED",
  payment_status: "REFUNDED",
  items: [],
  statusHistory: [],
  createdAt: "2026-12-08T00:00:00Z",
  ...overrides,
});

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

  it("styles PAYMENT: REFUNDED in sky blue and hides Mark Payment Paid unless UNPAID", async () => {
    mockFetchAdminOrderDetail.mockResolvedValueOnce(
      getMockAdminOrderDetail({ status: "delivered", paymentStatus: "REFUNDED", payment_status: "REFUNDED" })
    );

    await act(async () => {
      render(
        <Suspense fallback={null}>
          <OrderDetailPage params={Promise.resolve({ orderNumber: "ORD-REF-1" })} />
        </Suspense>
      );
    });

    await waitFor(() => {
      const badge = screen.getByText(/PAYMENT:\s*REFUNDED/i);
      expect(badge.className).toContain("sky");
    });
    expect(screen.queryByRole("button", { name: /Mark Payment Paid/i })).toBeNull();

    cleanup();
    mockFetchAdminOrderDetail.mockResolvedValueOnce(
      getMockAdminOrderDetail({
        orderNumber: "ORD-UNPAID-1",
        order_number: "ORD-UNPAID-1",
        status: "confirmed",
        paymentStatus: "UNPAID",
        payment_status: "UNPAID",
      })
    );

    await act(async () => {
      render(
        <Suspense fallback={null}>
          <OrderDetailPage params={Promise.resolve({ orderNumber: "ORD-UNPAID-1" })} />
        </Suspense>
      );
    });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Mark Payment Paid/i })).toBeTruthy();
      expect(screen.getByRole("button", { name: /Re-check with Bakong/i })).toBeTruthy();
    });

    mockRecheckOrderBakongPayment.mockResolvedValueOnce({
      status: "SUCCESS",
      message: "Payment verified and Order Service notified.",
    });
    mockFetchAdminOrderDetail.mockResolvedValueOnce(
      getMockAdminOrderDetail({
        orderNumber: "ORD-UNPAID-1",
        order_number: "ORD-UNPAID-1",
        status: "processing",
        paymentStatus: "PAID",
        payment_status: "PAID",
      })
    );

    fireEvent.click(screen.getByRole("button", { name: /Re-check with Bakong/i }));
    await waitFor(() => {
      expect(mockRecheckOrderBakongPayment).toHaveBeenCalledWith("ord-uuid-1");
      expect(screen.getByText(/Payment verified and Order Service notified/i)).toBeTruthy();
    });

    // Hidden on COD orders
    cleanup();
    mockFetchAdminOrderDetail.mockResolvedValueOnce(
      getMockAdminOrderDetail({
        orderNumber: "ORD-COD-1",
        order_number: "ORD-COD-1",
        status: "confirmed",
        paymentStatus: "UNPAID",
        payment_status: "UNPAID",
        customer: {
          name: "Sokha",
          email: "sokha@example.com",
          phone: "012889900",
          address: "St 310, Phnom Penh",
          cityProvince: "Phnom Penh",
          streetAddress: "St 310",
          shippingMethod: "phnom_penh_express",
          shippingCost: 2.5,
          paymentMethod: "cod",
        },
      })
    );
    await act(async () => {
      render(
        <Suspense fallback={null}>
          <OrderDetailPage params={Promise.resolve({ orderNumber: "ORD-COD-1" })} />
        </Suspense>
      );
    });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Mark Payment Paid/i })).toBeTruthy();
    });
    expect(screen.queryByRole("button", { name: /Re-check with Bakong/i })).toBeNull();
  });
});
