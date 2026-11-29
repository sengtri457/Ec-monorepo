import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  checkPaymentStatus,
  verifyPayment,
  updateRiderLocation,
} from "@/lib/api";

describe("API token forwarding", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ status: "PENDING" }),
    } as Response);
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("forwards X-Order-Token on checkPaymentStatus", async () => {
    await checkPaymentStatus("pay-123", "order-tok-abc");
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
    const [, init] = vi.mocked(globalThis.fetch).mock.calls[0];
    expect((init?.headers as Record<string, string>)["X-Order-Token"]).toBe(
      "order-tok-abc"
    );
  });

  it("forwards X-Order-Token on verifyPayment", async () => {
    await verifyPayment("pay-123", "order-tok-xyz");
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
    const [, init] = vi.mocked(globalThis.fetch).mock.calls[0];
    expect((init?.headers as Record<string, string>)["X-Order-Token"]).toBe(
      "order-tok-xyz"
    );
  });

  it("forwards X-Rider-Token on updateRiderLocation", async () => {
    await updateRiderLocation(
      "KH-20261129-AA11",
      { latitude: 11.56, longitude: 104.91 },
      "rider-tok-999"
    );
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
    const [, init] = vi.mocked(globalThis.fetch).mock.calls[0];
    expect((init?.headers as Record<string, string>)["X-Rider-Token"]).toBe(
      "rider-tok-999"
    );
  });
});
