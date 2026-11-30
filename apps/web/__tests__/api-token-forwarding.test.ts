import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  checkPaymentStatus,
  verifyPayment,
  fetchOrderDetail,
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

  it("forwards X-Order-Token on fetchOrderDetail primary and payment lookups", async () => {
    vi.mocked(globalThis.fetch)
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({
          id: "11111111-2222-3333-4444-555555555555",
          order_number: "CLO-20261129-ABC123",
          created_at: "2026-11-29T00:00:00Z",
          customer_name: "Guest Buyer",
          customer_email: "guest@example.com",
          customer_phone: "012345678",
          street_address: "St 310",
          city_province: "Phnom Penh",
          shipping_cost: "2.50",
          subtotal: "20.00",
          total_usd: "22.50",
          status: "PENDING",
          payment_status: "UNPAID",
          guest_access_token: "guest-tok-999",
        }),
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ payment_method: "KHQR" }),
      } as Response);

    const detail = await fetchOrderDetail("CLO-20261129-ABC123", "guest-tok-999");
    expect(detail?.customer.paymentMethod).toBe("khqr");
    expect(globalThis.fetch).toHaveBeenCalledTimes(2);
    const [firstUrl, firstInit] = vi.mocked(globalThis.fetch).mock.calls[0];
    const [secondUrl, secondInit] = vi.mocked(globalThis.fetch).mock.calls[1];
    expect(String(firstUrl)).toContain("token=guest-tok-999");
    expect((firstInit?.headers as Record<string, string>)["X-Order-Token"]).toBe("guest-tok-999");
    expect(String(secondUrl)).toContain("/payments/order/11111111-2222-3333-4444-555555555555/");
    expect((secondInit?.headers as Record<string, string>)["X-Order-Token"]).toBe("guest-tok-999");
  });
});
