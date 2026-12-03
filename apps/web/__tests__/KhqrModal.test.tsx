import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import KhqrModal from "@/components/KhqrModal";
import * as api from "@/lib/api";

vi.mock("@/components/BakongKhqrCard", () => ({
  default: () => <div data-testid="khqr-card">QR</div>,
}));

describe("KhqrModal payment verification", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("shows an error and stays open without calling onSuccess when verifyPayment rejects", async () => {
    vi.spyOn(api, "checkPaymentStatus").mockResolvedValue({
      payment_id: "pay-1",
      order_number: "CLO-2026-001",
      status: "PENDING",
      amount_usd: "25.00",
      amount_khr: 102500,
    });
    vi.spyOn(api, "verifyPayment").mockRejectedValue(
      new Error("Direct public payment verification is disabled")
    );

    const onSuccess = vi.fn();
    render(
      <KhqrModal
        isOpen={true}
        onClose={vi.fn()}
        onSuccess={onSuccess}
        paymentId="pay-1"
        orderNumber="CLO-2026-001"
        orderToken="tok-123"
        khqrPayload="000201"
        amountUsd={25}
        amountKhr={102500}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Simulate Bakong Pay/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Direct public payment verification is disabled/i)
      ).toBeTruthy();
    });
    expect(screen.queryByText(/Payment Confirmed!/i)).toBeNull();
    expect(onSuccess).not.toHaveBeenCalled();
  });
});
