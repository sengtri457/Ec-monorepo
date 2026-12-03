import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { adminApiClient } from "@/lib/adminApiClient";
import { fetchAdminProducts, deleteAdminProduct } from "@/lib/api/catalogApi";
import { fetchAdminOrders, updateAdminOrderStatus } from "@/lib/api/ordersApi";
import { fetchInventory, adjustStock, fetchStockMovements } from "@/lib/api/inventoryApi";
import { setStorageItem, getStorageItem } from "@/lib/storage";

describe("adminApiClient & admin API modules", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("injects ec_admin_auth_token header and skips auth when skipAuth is true", async () => {
    setStorageItem("ec_admin_auth_token", "staff-jwt-123");
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ count: 0, results: [] }),
    } as Response);

    await fetchAdminProducts({ search: "jacket", department: "ALL", limit: 10 });
    const [url1, init1] = vi.mocked(globalThis.fetch).mock.calls[0];
    expect(String(url1)).toContain("/catalog/admin/products/?search=jacket&limit=10");
    expect(String(url1)).not.toContain("department=ALL");
    expect((init1?.headers as Record<string, string>)["Authorization"]).toBe(
      "Bearer staff-jwt-123"
    );

    await adminApiClient("/auth/admin/login/", { method: "POST", skipAuth: true });
    const [, init2] = vi.mocked(globalThis.fetch).mock.calls[1];
    expect((init2?.headers as Record<string, string>)["Authorization"]).toBeUndefined();
  });

  it("clears admin session storage and dispatches admin:auth-expired on 401", async () => {
    setStorageItem("ec_admin_auth_token", "expired-staff");
    setStorageItem("ec_admin_user", { email: "admin@clothes.ec" });
    const expiredSpy = vi.fn();
    window.addEventListener("admin:auth-expired", expiredSpy);

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ error: { message: "Staff token expired" } }),
    } as Response);

    await expect(adminApiClient("/orders/admin/stats/")).rejects.toThrow("Staff token expired");
    expect(getStorageItem("ec_admin_auth_token", null)).toBeNull();
    expect(getStorageItem("ec_admin_user", null)).toBeNull();
    expect(expiredSpy).toHaveBeenCalledTimes(1);

    window.removeEventListener("admin:auth-expired", expiredSpy);
  });

  it("serializes admin order and inventory filters cleanly", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ count: 0, results: [] }),
    } as Response);

    await fetchAdminOrders({ status: "ALL", payment_status: "PAID", search: "CLO" });
    const [ordersUrl] = vi.mocked(globalThis.fetch).mock.calls[0];
    expect(String(ordersUrl)).toContain("/orders/admin/?payment_status=PAID&search=CLO");
    expect(String(ordersUrl)).not.toContain("status=ALL");

    await updateAdminOrderStatus("CLO-2026-001", { status: "CONFIRMED", notes: "OK" });
    const [patchUrl, patchInit] = vi.mocked(globalThis.fetch).mock.calls[1];
    expect(String(patchUrl)).toContain("/orders/admin/CLO-2026-001/status/");
    expect(patchInit?.method).toBe("PATCH");

    await fetchInventory({ status: "all", search: "SKU-1" });
    const [invUrl] = vi.mocked(globalThis.fetch).mock.calls[2];
    expect(String(invUrl)).toContain("/inventory/admin/?search=SKU-1");
    expect(String(invUrl)).not.toContain("status=all");

    await adjustStock({ variant_id: 7, quantity_change: 5, movement_type: "RESTOCK" });
    const [adjUrl, adjInit] = vi.mocked(globalThis.fetch).mock.calls[3];
    expect(String(adjUrl)).toContain("/inventory/admin/adjust/");
    expect(adjInit?.method).toBe("POST");

    await fetchStockMovements({ movement_type: "all", sku: "SKU-1" });
    const [movUrl] = vi.mocked(globalThis.fetch).mock.calls[4];
    expect(String(movUrl)).toContain("/inventory/admin/movements/?sku=SKU-1");
  });

  it("handles HTTP 204 No Content in adminApiClient and deleteAdminProduct", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 204,
      json: async () => {
        throw new SyntaxError("Unexpected end of JSON input");
      },
    } as unknown as Response);

    await expect(deleteAdminProduct(42)).resolves.toBeUndefined();
  });
});
