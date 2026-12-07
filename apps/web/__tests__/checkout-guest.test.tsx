import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import CheckoutPage from "@/app/checkout/page";

const replaceMock = vi.fn();
const pushMock = vi.fn();
const removeSelectedItemsMock = vi.fn();
const submitOrderCheckoutMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: replaceMock,
    push: pushMock,
  }),
}));

vi.mock("next/link", () => ({
  default: ({ children, href, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("@/context/CartContext", () => ({
  useCart: () => ({
    isLoaded: true,
    selectedItems: [
      {
        id: "item-1",
        productId: 1,
        variantId: 10,
        sku: "TEE-BLK-M",
        title: "Organic Cotton Tee",
        price: 25,
        quantity: 1,
        selectedSize: "M",
        selectedColor: "Black",
        thumbnail: "/collection/ctrl-tee.webp",
      },
    ],
    selectedItemCount: 1,
    selectedSubtotal: 25,
    removeSelectedItems: removeSelectedItemsMock,
  }),
}));

vi.mock("@/context/AuthContext", () => ({
  DEMO_USERS: [],
  useAuth: () => ({
    isLoaded: true,
    user: null,
    loginWithDemo: vi.fn(),
  }),
}));

vi.mock("@/lib/api", () => ({
  submitOrderCheckout: (...args: unknown[]) => submitOrderCheckoutMock(...args),
}));

vi.mock("@/components/OrderStepper", () => ({
  default: () => <div data-testid="order-stepper" />,
}));

vi.mock("@/components/KhqrModal", () => ({
  default: ({ isOpen, onClose, orderNumber }: { isOpen: boolean; onClose: () => void; orderNumber: string }) =>
    isOpen ? (
      <div data-testid="khqr-modal" data-order={orderNumber}>
        <button type="button" onClick={onClose}>
          Close Modal
        </button>
      </div>
    ) : null,
}));

describe("CheckoutPage guest checkout and duplicate KHQR prevention", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.sessionStorage.clear();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders Checkout form for unauthenticated guest without redirecting to /login", () => {
    render(<CheckoutPage />);
    expect(replaceMock).not.toHaveBeenCalledWith("/login?redirect=/checkout");
    expect(screen.getByRole("heading", { name: /Checkout/i })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Confirm Order/i })).toBeTruthy();
  });

  it("reuses active pending KHQR payment instead of submitting duplicate order when modal is closed and reopened", async () => {
    submitOrderCheckoutMock.mockResolvedValue({
      order: {
        id: "ord-uuid-1",
        order_number: "CLO-KHQR-1",
        guest_access_token: "guest-tok-1",
        total_usd: "27.50",
        total_khr: 112750,
        tax: "0.00",
        tracking_number: "KH-123456",
      },
      payment: {
        id: "pay-1",
        khqr_payload: "000201-khqr-1",
        expires_at: new Date(Date.now() + 15 * 60 * 1000).toISOString(),
        amount_usd: "27.50",
        amount_khr: 112750,
      },
    });

    render(<CheckoutPage />);

    fireEvent.change(screen.getByPlaceholderText(/e\.g\. Sophea Chan/i), {
      target: { value: "Sokha Guest" },
    });
    fireEvent.change(screen.getByPlaceholderText(/e\.g\. 012 345 678/i), {
      target: { value: "012345678" },
    });
    fireEvent.change(screen.getByPlaceholderText(/e\.g\. House #42, Street 310/i), {
      target: { value: "House #12, St 200" },
    });

    const submitBtn = screen.getByRole("button", { name: /Confirm Order/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(submitOrderCheckoutMock).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId("khqr-modal")).toBeTruthy();
    });

    // Close modal and click Confirm Order again for the same cart & details
    fireEvent.click(screen.getByRole("button", { name: /Close Modal/i }));
    expect(screen.queryByTestId("khqr-modal")).toBeNull();

    fireEvent.click(submitBtn);
    await waitFor(() => {
      expect(screen.getByTestId("khqr-modal")).toBeTruthy();
    });
    expect(submitOrderCheckoutMock).toHaveBeenCalledTimes(1);
    expect(window.sessionStorage.getItem("order_token:CLO-KHQR-1")).toBe("guest-tok-1");
  });
});
