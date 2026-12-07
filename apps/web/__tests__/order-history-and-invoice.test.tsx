import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor, cleanup } from "@testing-library/react";
import OrderHistoryTab from "@/app/profile/components/OrderHistoryTab";
import InvoiceClient from "@/components/InvoiceClient";
import * as api from "@/lib/api";

vi.mock("next/link", () => ({
  default: ({ children, href, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("next/image", () => ({
  default: ({ src, alt, fill: _fill, ...rest }: { src: string; alt: string; fill?: boolean; [key: string]: unknown }) => {
    void _fill;
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt={alt} {...rest} />;
  },
}));

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(""),
}));

vi.mock("@/components/OrderStepper", () => ({
  default: () => <div data-testid="order-stepper" />,
}));

vi.mock("@/components/KhqrModal", () => ({
  default: () => null,
}));

describe("OrderHistoryTab & InvoiceClient status accuracy", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders 'No orders yet' empty state instead of fake demo orders when backend returns []", async () => {
    vi.spyOn(api, "fetchCustomerOrders").mockResolvedValue([]);

    render(<OrderHistoryTab />);

    await waitFor(() => {
      expect(screen.getByText("No orders yet")).toBeTruthy();
    });
    expect(screen.queryByText(/ORD-20261122-8492/)).toBeNull();
    expect(screen.queryByText(/Sophea Chan/)).toBeNull();
  });

  it("renders Shipped and Cancelled badges accurately instead of Pending", async () => {
    vi.spyOn(api, "fetchCustomerOrders").mockResolvedValue([
      {
        id: "CLO-SHIP-1",
        createdAt: "2026-12-05T10:00:00Z",
        customer: {
          name: "Dara",
          email: "dara@example.com",
          phone: "012111222",
          address: "St 310",
          streetAddress: "St 310",
          cityProvince: "Phnom Penh",
          paymentMethod: "khqr",
        },
        items: [],
        subtotal: 40,
        shippingCost: 0,
        tax: 0,
        total: 40,
        status: "shipped",
        paymentStatus: "PAID",
      },
      {
        id: "CLO-CANC-1",
        createdAt: "2026-12-04T10:00:00Z",
        customer: {
          name: "Dara",
          email: "dara@example.com",
          phone: "012111222",
          address: "St 310",
          streetAddress: "St 310",
          cityProvince: "Phnom Penh",
          paymentMethod: "khqr",
        },
        items: [],
        subtotal: 30,
        shippingCost: 0,
        tax: 0,
        total: 30,
        status: "cancelled",
        paymentStatus: "UNPAID",
      },
    ]);

    render(<OrderHistoryTab />);

    await waitFor(() => {
      expect(screen.getByText("CLO-SHIP-1")).toBeTruthy();
    });
    expect(screen.getByText(/Out for Delivery|Shipped/i)).toBeTruthy();
    expect(screen.getByText("Cancelled")).toBeTruthy();
    expect(screen.queryByText("Pending")).toBeNull();
  });

  it("InvoiceClient renders 'Awaiting Payment' (never 'Paid') when UNPAID KHQR", async () => {
    vi.spyOn(api, "fetchOrderDetail").mockResolvedValue({
      id: "CLO-INV-UNPAID",
      createdAt: "2026-12-05T10:00:00Z",
      customer: {
        name: "Bopha",
        email: "bopha@example.com",
        phone: "012999888",
        address: "St 51",
        streetAddress: "St 51",
        cityProvince: "Phnom Penh",
        shippingMethod: "phnom_penh_express",
        paymentMethod: "khqr",
      },
      items: [],
      subtotal: 50,
      shippingCost: 2.5,
      tax: 0,
      total: 52.5,
      status: "pending",
      paymentStatus: "UNPAID",
    });

    render(<InvoiceClient orderId="CLO-INV-UNPAID" />);

    await waitFor(() => {
      expect(screen.getAllByText("CLO-INV-UNPAID").length).toBeGreaterThan(0);
    });
    expect(screen.getByText("Awaiting Payment")).toBeTruthy();
  });
});
