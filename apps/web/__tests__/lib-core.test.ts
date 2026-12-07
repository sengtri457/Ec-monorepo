import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { validateCustomer, CheckoutFormState } from "@/lib/validation";
import {
  crc16Ccitt,
  getAcquiringBank,
  buildBakongKhqr,
  extractAccountIdFromKhqr,
} from "@/lib/khqr";
import { apiClient, getApiBase } from "@/lib/apiClient";
import { transformDjangoProduct, fetchCatalogProducts, deleteCustomerAddress } from "@/lib/api";
import { getOrderById, saveOrder } from "@/lib/orders";
import { setStorageItem, getStorageItem } from "@/lib/storage";

const baseValidCustomer: CheckoutFormState = {
  name: "Sophea Chan",
  email: "sophea.chan@example.com",
  phone: "012 345 678",
  address: "St 310, BKK1, Phnom Penh",
  cityProvince: "Phnom Penh",
  khanDistrict: "Boeng Keng Kang (BKK)",
  streetAddress: "House #12, Street 310",
  shippingMethod: "phnom_penh_express",
  shippingCost: 2.5,
  paymentMethod: "khqr",
};

describe("validateCustomer", () => {
  it("accepts a valid Phnom Penh checkout form", () => {
    const res = validateCustomer(baseValidCustomer);
    expect(res.isValid).toBe(true);
    expect(res.errors).toEqual({});
  });

  it("accepts +855 international format and provincial address without khanDistrict", () => {
    const res = validateCustomer({
      ...baseValidCustomer,
      phone: "+855 12 345 678",
      cityProvince: "Siem Reap",
      khanDistrict: "",
    });
    expect(res.isValid).toBe(true);
  });

  it("requires khanDistrict when cityProvince is Phnom Penh", () => {
    const res = validateCustomer({
      ...baseValidCustomer,
      khanDistrict: "",
    });
    expect(res.isValid).toBe(false);
    expect(res.errors.khanDistrict).toBeTruthy();
  });

  it("rejects invalid phone, short name, and malformed email", () => {
    const res = validateCustomer({
      ...baseValidCustomer,
      name: "A",
      phone: "123",
      email: "not-an-email",
    });
    expect(res.isValid).toBe(false);
    expect(res.errors.name).toBeTruthy();
    expect(res.errors.phone).toBeTruthy();
    expect(res.errors.email).toBeTruthy();
  });

  it("validates card fields when paymentMethod is card", () => {
    const res = validateCustomer({
      ...baseValidCustomer,
      paymentMethod: "card",
      cardNumber: "123",
      cardExpiry: "1234",
      cardCvc: "1",
    });
    expect(res.isValid).toBe(false);
    expect(res.errors.cardNumber).toBeTruthy();
    expect(res.errors.cardExpiry).toBeTruthy();
    expect(res.errors.cardCvc).toBeTruthy();
  });
});

describe("KHQR utilities", () => {
  it("computes standard CRC-16/CCITT-FALSE checksum", () => {
    expect(crc16Ccitt("123456789")).toBe("29B1");
  });

  it("maps Cambodian bank domain suffixes accurately", () => {
    expect(getAcquiringBank("clothes@abaa")).toBe("ABA Bank");
    expect(getAcquiringBank("shop@aclb")).toBe("ACLEDA Bank");
    expect(getAcquiringBank("shop@wing")).toBe("Wing Bank");
    expect(getAcquiringBank("unknown@custom")).toBe("Bakong");
    expect(getAcquiringBank("plainaccount")).toBe("Bakong");
  });

  it("builds valid EMVCo dynamic KHQR payload with CRC tag 63 and extracts account ID", () => {
    const { qr } = buildBakongKhqr({
      accountId: "clothes@abaa",
      merchantName: "Clothes Apparel Co",
      merchantCity: "Phnom Penh",
      amount: 25.5,
      currency: "USD",
      billNumber: "CLO-1001",
    });

    expect(qr.startsWith("000201010212")).toBe(true);
    expect(qr).toContain("5303840");
    expect(qr).toContain("540425.5");
    expect(qr).toContain("5802KH");
    const preCrc = qr.slice(0, -4);
    const crc = qr.slice(-4);
    expect(preCrc.endsWith("6304")).toBe(true);
    expect(crc16Ccitt(preCrc)).toBe(crc);
    expect(extractAccountIdFromKhqr(qr)).toBe("clothes@abaa");
  });

  it("encodes KHR currency code 116 when currency is KHR", () => {
    const { qr } = buildBakongKhqr({
      accountId: "clothes@bkrt",
      amount: 41000,
      currency: "KHR",
    });
    expect(qr).toContain("5303116");
  });
});

describe("apiClient & transformDjangoProduct", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("injects Bearer token, X-Session-Key, and filtered query params", async () => {
    setStorageItem("clothes_auth_token", "jwt-abc");
    setStorageItem("clothes_session_key", "sess-xyz");

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ ok: true }),
    } as Response);

    const res = await apiClient<{ ok: boolean }>("/catalog/products/", {
      params: { search: "linen", department: "", limit: 10, unused: undefined },
    });

    expect(res.ok).toBe(true);
    const [url, init] = vi.mocked(globalThis.fetch).mock.calls[0];
    expect(String(url)).toContain("/catalog/products/?search=linen&limit=10");
    expect(String(url)).not.toContain("department=");
    const headers = init?.headers as Record<string, string>;
    expect(headers["Authorization"]).toBe("Bearer jwt-abc");
    expect(headers["X-Session-Key"]).toBe("sess-xyz");
  });

  it("clears auth token and dispatches clothes:auth-expired on 401", async () => {
    setStorageItem("clothes_auth_token", "expired-tok");
    const eventSpy = vi.fn();
    window.addEventListener("clothes:auth-expired", eventSpy);

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ detail: "Token expired" }),
    } as Response);

    await expect(apiClient("/users/me/")).rejects.toThrow("Token expired");
    expect(getStorageItem("clothes_auth_token", null)).toBeNull();
    expect(eventSpy).toHaveBeenCalledTimes(1);

    window.removeEventListener("clothes:auth-expired", eventSpy);
  });

  it("preserves explicit zero total_stock in transformDjangoProduct", () => {
    const product = transformDjangoProduct({
      id: 42,
      slug: "sold-out-jacket",
      title: "Sold Out Jacket",
      price: "89.50",
      thumbnail: "/img.webp",
      total_stock: 0,
      variants: [
        {
          id: 101,
          sku: "JKT-M",
          size: "M",
          color: "Black",
          price: "89.50",
          stock: 0,
          is_default: true,
        },
      ],
    });

    expect(product.price).toBe(89.5);
    expect(product.stock).toBe(0);
    expect(product.sizes).toEqual(["M"]);
    expect(product.variants?.[0].price).toBe(89.5);
  });

  it("handles HTTP 204 No Content in apiClient and deleteCustomerAddress", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 204,
      json: async () => {
        throw new SyntaxError("Unexpected end of JSON input");
      },
    } as unknown as Response);

    await expect(deleteCustomerAddress(9)).resolves.toBe(true);
  });

  it("returns undefined from getOrderById when requested order ID does not match", () => {
    saveOrder({
      id: "CLO-2026-REAL",
      createdAt: "2026-12-01T00:00:00Z",
      customer: {
        name: "Sophea",
        email: "s@example.com",
        phone: "012345678",
        address: "St 310",
        streetAddress: "St 310",
        cityProvince: "Phnom Penh",
        shippingMethod: "phnom_penh_express",
        shippingCost: 2.5,
        paymentMethod: "khqr",
      },
      items: [],
      subtotal: 20,
      shippingCost: 2.5,
      tax: 0,
      total: 22.5,
      status: "confirmed",
    });

    expect(getOrderById("CLO-2026-REAL")?.id).toBe("CLO-2026-REAL");
    expect(getOrderById("CLO-DOES-NOT-EXIST")).toBeUndefined();
  });

  it("follows DRF pagination next links in fetchCatalogProducts and maps updatedAt and images", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          next: "http://product-service:8000/api/v1/catalog/products/?page=2",
          results: [
            {
              id: 1,
              slug: "item-1",
              title: "Item 1",
              price: "20.00",
              thumbnail: "/a.webp",
              updated_at: "2026-12-01T00:00:00Z",
              images: [{ id: 10, image_url: "/a-alt.webp", alt_text: "Alt", is_primary: false }],
            },
          ],
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          next: null,
          results: [
            {
              id: 25,
              slug: "item-25",
              title: "Item 25",
              price: "30.00",
              thumbnail: "/b.webp",
              updated_at: "2026-12-02T00:00:00Z",
            },
          ],
        }),
      });
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    const products = await fetchCatalogProducts();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(products).toHaveLength(2);
    expect(products[0].updatedAt).toBe("2026-12-01T00:00:00Z");
    expect(products[0].images?.[0].imageUrl).toBe("/a-alt.webp");
    expect(products[1].slug).toBe("item-25");
  });

  it("defaults getApiBase() to http://127.0.0.1/api/v1 on port 80", () => {
    const prevPublic = process.env.NEXT_PUBLIC_API_URL;
    const prevInternal = process.env.INTERNAL_API_URL;
    delete process.env.NEXT_PUBLIC_API_URL;
    delete process.env.INTERNAL_API_URL;
    try {
      expect(getApiBase()).toBe("http://127.0.0.1/api/v1");
    } finally {
      if (prevPublic !== undefined) process.env.NEXT_PUBLIC_API_URL = prevPublic;
      if (prevInternal !== undefined) process.env.INTERNAL_API_URL = prevInternal;
    }
  });

  it("attempts silent JWT refresh via /auth/refresh/ on 401 when refresh token exists", async () => {
    setStorageItem("clothes_auth_token", "expired-access");
    setStorageItem("clothes_refresh_token", "valid-refresh");
    const eventSpy = vi.fn();
    window.addEventListener("clothes:auth-expired", eventSpy);

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Access expired" }),
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ access: "fresh-access-tok", refresh: "fresh-refresh-tok" }),
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ id: 1, email: "user@clothes.ec" }),
      } as Response);
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    const data = await apiClient<{ id: number }>("/users/me/");
    expect(data.id).toBe(1);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(String(fetchMock.mock.calls[1][0])).toContain("/auth/refresh/");
    expect(getStorageItem("clothes_auth_token", null)).toBe("fresh-access-tok");
    expect(eventSpy).not.toHaveBeenCalled();

    window.removeEventListener("clothes:auth-expired", eventSpy);
  });
});
