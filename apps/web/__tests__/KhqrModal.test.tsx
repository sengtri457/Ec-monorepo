import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup, act } from "@testing-library/react";
import KhqrModal from "@/components/KhqrModal";
import * as api from "@/lib/api";

const getMockKhqrModalProps = (
  overrides?: Partial<React.ComponentProps<typeof KhqrModal>>
): React.ComponentProps<typeof KhqrModal> => ({
  isOpen: true,
  onClose: vi.fn(),
  onSuccess: vi.fn(),
  paymentId: "pay-1",
  orderNumber: "CLO-2026-001",
  orderToken: "tok-123",
  khqrPayload: "000201-initial",
  amountUsd: 25,
  amountKhr: 102500,
  ...overrides,
});

vi.mock("@/components/BakongKhqrCard", () => ({
  default: ({ payload, merchantName }: { payload: string; merchantName?: string }) => (
    <div data-testid="khqr-card" data-payload={payload} data-merchant={merchantName || ""}>
      QR
    </div>
  ),
}));

describe("KhqrModal payment verification, demo gating, and QR refresh", () => {
  const originalDemoFlag = process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT;

  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
    cleanup();
    vi.restoreAllMocks();
    if (originalDemoFlag === undefined) {
      delete process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT;
    } else {
      process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT = originalDemoFlag;
    }
  });

  it("hides the demo payment button unless NEXT_PUBLIC_ALLOW_DEMO_PAYMENT is true", async () => {
    delete process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT;
    vi.spyOn(api, "checkPaymentStatus").mockResolvedValue({
      payment_id: "pay-1",
      order_number: "CLO-2026-001",
      status: "PENDING",
      amount_usd: "25.00",
      amount_khr: 102500,
    });

    render(
      <KhqrModal
        isOpen={true}
        onClose={vi.fn()}
        onSuccess={vi.fn()}
        paymentId="pay-1"
        orderNumber="CLO-2026-001"
        orderToken="tok-123"
        khqrPayload="000201-initial"
        amountUsd={25}
        amountKhr={102500}
      />
    );

    await waitFor(() => {
      expect(api.checkPaymentStatus).toHaveBeenCalled();
    });
    expect(screen.queryByRole("button", { name: /Simulate Bakong Pay/i })).toBeNull();
  });

  it("shows an error and stays open without calling onSuccess when verifyPayment rejects in demo mode", async () => {
    process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT = "true";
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

  it("shows expired state on EXPIRED poll and rotates payload via refreshKhqrPayment", async () => {
    delete process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT;
    vi.spyOn(api, "checkPaymentStatus").mockResolvedValue({
      payment_id: "pay-exp",
      order_number: "CLO-2026-002",
      status: "EXPIRED",
      amount_usd: "40.00",
      amount_khr: 164000,
      is_expired: true,
    });
    const refreshSpy = vi.spyOn(api, "refreshKhqrPayment").mockResolvedValue({
      id: "pay-exp",
      order_number: "CLO-2026-002",
      status: "PENDING",
      amount_usd: "40.00",
      amount_khr: 164000,
      khqr_payload: "000201-refreshed-payload",
      khqr_md5: "new-md5-hash",
      expires_at: new Date(Date.now() + 15 * 60 * 1000).toISOString(),
    });

    render(
      <KhqrModal
        isOpen={true}
        onClose={vi.fn()}
        onSuccess={vi.fn()}
        paymentId="pay-exp"
        orderNumber="CLO-2026-002"
        orderToken="tok-exp"
        khqrPayload="000201-old-payload"
        amountUsd={40}
        amountKhr={164000}
      />
    );

    const refreshBtn = await screen.findByRole("button", { name: /Refresh Payment QR/i });
    fireEvent.click(refreshBtn);

    await waitFor(() => {
      expect(refreshSpy).toHaveBeenCalledWith("pay-exp", "tok-exp");
      expect(screen.getByTestId("khqr-card").getAttribute("data-payload")).toBe(
        "000201-refreshed-payload"
      );
    });
  });

  it("closes when Escape key is pressed", () => {
    vi.spyOn(api, "checkPaymentStatus").mockResolvedValue({
      payment_id: "pay-esc",
      order_number: "CLO-ESC-1",
      status: "PENDING",
      amount_usd: "25.00",
      amount_khr: 102500,
    });
    const onClose = vi.fn();
    render(
      <KhqrModal
        isOpen={true}
        onClose={onClose}
        onSuccess={vi.fn()}
        paymentId="pay-esc"
        orderNumber="CLO-ESC-1"
        khqrPayload="000201-esc"
        amountUsd={25}
        amountKhr={102500}
      />
    );
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("polls checkPaymentStatus every 3s without re-triggering on every 1s countdown tick", async () => {
    vi.useFakeTimers();
    const checkSpy = vi.spyOn(api, "checkPaymentStatus").mockResolvedValue({
      payment_id: "pay-poll",
      order_number: "CLO-POLL-1",
      status: "PENDING",
      amount_usd: "25.00",
      amount_khr: 102500,
    });

    const props = getMockKhqrModalProps({
      paymentId: "pay-poll",
      orderNumber: "CLO-POLL-1",
      expiresAt: new Date(Date.now() + 5 * 60 * 1000).toISOString(),
    });

    render(<KhqrModal {...props} />);

    // Flush mount microtasks & initial immediate poll
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(checkSpy).toHaveBeenCalledTimes(1);

    // Advance 3.1 seconds (3 countdown ticks + 1st 3s polling interval)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3100);
    });

    expect(checkSpy).toHaveBeenCalledTimes(2);
  });

  it("displays amber warning banner when status poll reports provider_auth_error and switches to live Check Payment Status", async () => {
    process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT = "true";
    vi.spyOn(api, "checkPaymentStatus").mockResolvedValue({
      payment_id: "pay-auth-err",
      order_number: "CLO-AUTH-ERR-1",
      status: "PENDING",
      amount_usd: "0.01",
      amount_khr: 41,
      merchant_name: "SENGTREE bUN",
      verification_state: "provider_auth_error",
      verification_message: "Automatic Bakong verification authentication failed. Please contact support.",
    });

    render(<KhqrModal {...getMockKhqrModalProps({ paymentId: "pay-auth-err", orderNumber: "CLO-AUTH-ERR-1" })} />);

    const banner = await screen.findByRole("status");
    expect(banner.textContent).toContain("Automatic Bakong verification authentication failed");
    expect(screen.getByTestId("khqr-card").getAttribute("data-merchant")).toBe("SENGTREE bUN");
    expect(screen.queryByRole("button", { name: /Simulate Bakong Pay/i })).toBeNull();
    expect(screen.getByRole("button", { name: /Check Payment Status/i })).toBeTruthy();
  });

  it("shows live Check Payment Status button when demo mode is off, handles 402 rejection, and confirms on 200", async () => {
    delete process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT;
    vi.spyOn(api, "checkPaymentStatus").mockResolvedValue({
      payment_id: "pay-live-1",
      order_number: "CLO-LIVE-1",
      status: "PENDING",
      amount_usd: "0.01",
      amount_khr: 41,
      merchant_name: "Clothes Apparel Co",
      verification_state: "ok",
    });
    const verifySpy = vi
      .spyOn(api, "verifyPayment")
      .mockRejectedValueOnce(new Error("Payment has not been received by Bakong yet."))
      .mockResolvedValueOnce({ status: "SUCCESS" });

    render(
      <KhqrModal
        {...getMockKhqrModalProps({
          paymentId: "pay-live-1",
          orderNumber: "CLO-LIVE-1",
          orderToken: "tok-live-1",
          merchantName: "Clothes Apparel Co",
        })}
      />
    );

    const checkBtn = await screen.findByRole("button", { name: /Check Payment Status/i });
    fireEvent.click(checkBtn);

    const errBanner = await screen.findByRole("alert");
    expect(errBanner.textContent).toContain("Payment has not been received by Bakong yet.");
    expect(verifySpy).toHaveBeenCalledWith("pay-live-1", "tok-live-1");

    fireEvent.click(screen.getByRole("button", { name: /Check Payment Status/i }));
    await waitFor(() => {
      expect(screen.getByText(/Payment Confirmed!/i)).toBeTruthy();
    });
  });

  it("stops 3s auto-polling on provider_rate_limited while keeping manual Check Payment Status active", async () => {
    vi.useFakeTimers();
    const checkSpy = vi.spyOn(api, "checkPaymentStatus").mockResolvedValue({
      payment_id: "pay-rl",
      order_number: "CLO-RL-1",
      status: "PENDING",
      amount_usd: "0.01",
      amount_khr: 41,
      verification_state: "provider_rate_limited",
      verification_message: "NBC Bakong API daily request limit reached.",
    });

    render(
      <KhqrModal
        {...getMockKhqrModalProps({
          paymentId: "pay-rl",
          orderNumber: "CLO-RL-1",
          expiresAt: new Date(Date.now() + 5 * 60 * 1000).toISOString(),
        })}
      />
    );

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(checkSpy).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status").textContent).toContain("daily request limit reached");
    expect(screen.getByRole("button", { name: /Check Payment Status/i })).toBeTruthy();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(9500);
    });
    expect(checkSpy).toHaveBeenCalledTimes(1);
  });
});
