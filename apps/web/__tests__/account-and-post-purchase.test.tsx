import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";

const mockChangePassword = vi.fn();
const mockFetchCustomerOrders = vi.fn();
const mockCancelCustomerOrder = vi.fn();
const mockRequestOrderReturn = vi.fn();
const mockFetchServerCart = vi.fn();
const mockSyncServerCartItem = vi.fn();
const mockUpdateServerCartItem = vi.fn();
const mockRemoveServerCartItem = vi.fn();
const mockRequestPasswordReset = vi.fn();
const mockConfirmPasswordReset = vi.fn();

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams("token=tok-abc"),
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
  updateServerCartItem: (...args: unknown[]) => mockUpdateServerCartItem(...args),
  removeServerCartItem: (...args: unknown[]) => mockRemoveServerCartItem(...args),
  requestPasswordReset: (...args: unknown[]) => mockRequestPasswordReset(...args),
  confirmPasswordReset: (...args: unknown[]) => mockConfirmPasswordReset(...args),
}));

vi.mock("@/lib/orders", () => ({
  getOrders: () => [],
}));

import SecurityTab from "@/app/profile/components/SecurityTab";
import OrderHistoryTab from "@/app/profile/components/OrderHistoryTab";
import ForgotPasswordPage from "@/app/forgot-password/page";
import ResetPasswordPage from "@/app/reset-password/page";
import { CartProvider, useCart } from "@/context/CartContext";
import type { Order } from "@/types";

const getMockOrder = (overrides?: Partial<Order>): Order => ({
  id: "ORD-MOCK-1",
  backendId: "uuid-mock-1",
  createdAt: "2026-12-07T09:00:00Z",
  customer: {
    name: "Sokha",
    email: "sokha@example.com",
    phone: "012345678",
    address: "St 51",
    cityProvince: "Phnom Penh",
    streetAddress: "St 51",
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
  ...overrides,
});

function CartSyncProbe() {
  const { addItem, updateQty } = useCart();
  return (
    <div>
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
      <button type="button" onClick={() => updateQty("10-42-M-Sand", 3)}>
        Trigger Update 3
      </button>
      <button type="button" onClick={() => updateQty("10-42-M-Sand", 0)}>
        Trigger Remove 0
      </button>
    </div>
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
      getMockOrder({
        id: "ORD-CAN-1",
        backendId: "uuid-1",
        status: "confirmed",
        paymentStatus: "UNPAID",
      }),
      getMockOrder({
        id: "ORD-DEL-2",
        backendId: "uuid-2",
        subtotal: 60,
        shippingCost: 0,
        total: 60,
        status: "delivered",
        paymentStatus: "PAID",
      }),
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

  it("CartContext syncs addItem, updateQty, and zero-quantity removal when authenticated", async () => {
    window.localStorage.setItem("clothes_auth_token", "valid-jwt-token");
    mockFetchServerCart.mockResolvedValue([]);
    mockSyncServerCartItem.mockResolvedValue([{ id: 901, variant_id: 42, quantity: 1 }]);
    mockUpdateServerCartItem.mockResolvedValue([{ id: 901, variant_id: 42, quantity: 3 }]);
    mockRemoveServerCartItem.mockResolvedValue(undefined);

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

    fireEvent.click(screen.getByRole("button", { name: /Trigger Update 3/i }));
    await waitFor(() => {
      expect(mockUpdateServerCartItem).toHaveBeenCalledWith(901, { quantity: 3 });
    });

    fireEvent.click(screen.getByRole("button", { name: /Trigger Remove 0/i }));
    await waitFor(() => {
      expect(mockRemoveServerCartItem).toHaveBeenCalledWith(901);
    });
  });

  it("ForgotPasswordPage submits email recovery request and renders anti-enumeration status", async () => {
    mockRequestPasswordReset.mockResolvedValueOnce({
      message: "If an account exists for that email, a reset link has been sent.",
    });

    render(<ForgotPasswordPage />);

    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: "sophea.chan@gmail.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Send Reset Link/i }));

    await waitFor(() => {
      expect(mockRequestPasswordReset).toHaveBeenCalledWith("sophea.chan@gmail.com");
      expect(screen.getByText(/a reset link has been sent/i)).toBeTruthy();
    });
  });

  it("ResetPasswordPage validates short/mismatched passwords and submits valid reset token", async () => {
    mockConfirmPasswordReset.mockResolvedValueOnce({
      message: "Password has been reset successfully.",
    });

    render(<ResetPasswordPage />);

    const newPwdInput = screen.getByLabelText(/^New Password$/i);
    const confirmPwdInput = screen.getByLabelText(/^Confirm Password$/i);
    const submitBtn = screen.getByRole("button", { name: /Set New Password/i });

    fireEvent.change(newPwdInput, { target: { value: "short" } });
    fireEvent.change(confirmPwdInput, { target: { value: "short" } });
    fireEvent.click(submitBtn);
    expect(screen.getByText(/New password must be at least 8 characters/i)).toBeTruthy();
    expect(mockConfirmPasswordReset).not.toHaveBeenCalled();

    fireEvent.change(newPwdInput, { target: { value: "NewSecurePassword1!" } });
    fireEvent.change(confirmPwdInput, { target: { value: "DifferentPass1!" } });
    fireEvent.click(submitBtn);
    expect(screen.getByText(/Passwords do not match/i)).toBeTruthy();
    expect(mockConfirmPasswordReset).not.toHaveBeenCalled();

    fireEvent.change(confirmPwdInput, { target: { value: "NewSecurePassword1!" } });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(mockConfirmPasswordReset).toHaveBeenCalledWith({
        token: "tok-abc",
        new_password: "NewSecurePassword1!",
      });
      expect(screen.getByText(/Password has been reset successfully/i)).toBeTruthy();
    });
  });
});
