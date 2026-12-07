import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";

const mockChangePassword = vi.fn();
const mockFetchCustomerOrders = vi.fn();
const mockCancelCustomerOrder = vi.fn();
const mockRequestOrderReturn = vi.fn();
const mockFetchServerCart = vi.fn();
const mockSyncServerCartItem = vi.fn();
const mockRemoveServerCartItem = vi.fn();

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

vi.mock("next/image", () => ({
  default: ({ src, alt, ...rest }: { src: string; alt: string; [key: string]: unknown }) => (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={src} alt={alt} {...rest} />
  ),
}));

vi.mock("@/lib/api", () => ({
  changePassword: (...args: unknown[]) => mockChangePassword(...args),
  fetchCustomerOrders: (...args: unknown[]) => mockFetchCustomerOrders(...args),
  cancelCustomerOrder: (...args: unknown[]) => mockCancelCustomerOrder(...args),
  requestOrderReturn: (...args: unknown[]) => mockRequestOrderReturn(...args),
  fetchOrCreateOrderPayment: vi.fn(),
  fetchServerCart: (...args: unknown[]) => mockFetchServerCart(...args),
  syncServerCartItem: (...args: unknown[]) => mockSyncServerCartItem(...args),
  removeServerCartItem: (...args: unknown[]) => mockRemoveServerCartItem(...args),
}));

vi.mock("@/lib/orders", () => ({
  getOrders: () => [],
}));

import SecurityTab from "@/app/profile/components/SecurityTab";
import OrderHistoryTab from "@/app/profile/components/OrderHistoryTab";
import { CartProvider, useCart } from "@/context/CartContext";

function CartSyncProbe() {
  const { addItem } = useCart();
  return (
    <button
      type="button"
      onClick={() =>
        addItem({
          productId: 10,
          variantId: 42,
          sku: "LINEN-TEE-M",
          title: "Linen Tee",
          price: 28,
          thumbnail: "/collection/ctrl-blazer.webp",
          selectedSize: "M",
          selectedColor: "Sand",
        })
      }
    >
      Trigger Add
    </button>
  );
}

describe("Account Security, Post-Purchase Modals & Cart API Sync (Task 104)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
  });

  afterEach(() => {
    cleanup();
  });

  it("SecurityTab calls real changePassword API and surfaces server errors without fake timeout", async () => {
    mockChangePassword.mockRejectedValueOnce(new Error("Current password is incorrect."));

    render(
      <SecurityTab
        user={{ id: "1", name: "Sokha", email: "sokha@example.com" }}
        onLogout={vi.fn()}
      />
    );

    const passwordInputs = Array.from(document.querySelectorAll("input")) as HTMLInputElement[];
    fireEvent.change(passwordInputs[0], { target: { value: "wrongpass" } });
    fireEvent.change(passwordInputs[1], { target: { value: "NewSecurePass123!" } });
    fireEvent.change(passwordInputs[2], { target: { value: "NewSecurePass123!" } });

    fireEvent.click(screen.getByRole("button", { name: /Update Password/i }));

    await waitFor(() => {
      expect(mockChangePassword).toHaveBeenCalledWith({
        current_password: "wrongpass",
        new_password: "NewSecurePass123!",
      });
      expect(screen.getByText(/Current password is incorrect/i)).toBeTruthy();
    });
  });

  it("OrderHistoryTab renders Cancel Order for CONFIRMED and Request Return for DELIVERED and submits modals", async () => {
    mockFetchCustomerOrders.mockResolvedValue([
      {
        id: "ORD-CAN-1",
        backendId: "uuid-1",
        createdAt: "2026-12-07T09:00:00Z",
        customer: {
          name: "Sokha",
          email: "sokha@example.com",
          phone: "012345678",
          address: "St 51",
          shippingMethod: "phnom_penh_express",
          shippingCost: 2.5,
          paymentMethod: "cod",
        },
        items: [],
        subtotal: 40,
        shippingCost: 2.5,
        tax: 0,
        total: 42.5,
        status: "confirmed",
        paymentStatus: "UNPAID",
      },
      {
        id: "ORD-DEL-2",
        backendId: "uuid-2",
        createdAt: "2026-12-06T09:00:00Z",
        customer: {
          name: "Sokha",
          email: "sokha@example.com",
          phone: "012345678",
          address: "St 51",
          shippingMethod: "phnom_penh_express",
          shippingCost: 2.5,
          paymentMethod: "khqr",
        },
        items: [],
        subtotal: 60,
        shippingCost: 0,
        tax: 0,
        total: 60,
        status: "delivered",
        paymentStatus: "PAID",
      },
    ]);
    mockCancelCustomerOrder.mockResolvedValue({ ok: true });
    mockRequestOrderReturn.mockResolvedValue({ ok: true });

    render(<OrderHistoryTab />);

    await waitFor(() => {
      expect(screen.getByText(/ORD-CAN-1/)).toBeTruthy();
      expect(screen.getByText(/ORD-DEL-2/)).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Cancel Order$/i }));
    const cancelReasonInput = screen.getByLabelText(/Cancellation Reason/i);
    fireEvent.change(cancelReasonInput, { target: { value: "Changed mind" } });
    fireEvent.click(screen.getByRole("button", { name: /Confirm Cancellation/i }));

    await waitFor(() => {
      expect(mockCancelCustomerOrder).toHaveBeenCalledWith("ORD-CAN-1", "Changed mind", undefined);
    });

    fireEvent.click(screen.getByRole("button", { name: /^Request Return$/i }));
    const returnReasonInput = screen.getByLabelText(/Return Reason/i);
    fireEvent.change(returnReasonInput, { target: { value: "Need size L" } });
    fireEvent.click(screen.getByRole("button", { name: /Submit Return Request/i }));

    await waitFor(() => {
      expect(mockRequestOrderReturn).toHaveBeenCalledWith("ORD-DEL-2", "Need size L", undefined);
    });
  });

  it("CartContext calls syncServerCartItem when auth token exists in localStorage", async () => {
    window.localStorage.setItem("clothes_auth_token", "valid-jwt-token");
    mockFetchServerCart.mockResolvedValue([]);
    mockSyncServerCartItem.mockResolvedValue([]);

    render(
      <CartProvider>
        <CartSyncProbe />
      </CartProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: /Trigger Add/i }));

    await waitFor(() => {
      expect(mockSyncServerCartItem).toHaveBeenCalledWith(
        expect.objectContaining({
          variant_id: 42,
          quantity: 1,
          sku: "LINEN-TEE-M",
        })
      );
    });
  });
});
