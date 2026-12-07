import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

vi.mock("@/lib/api", () => ({
  fetchCatalogProducts: vi.fn(),
}));

import { fetchCatalogProducts } from "@/lib/api";
import robots from "@/app/robots";
import sitemap from "@/app/sitemap";
import webNextConfig from "@/next.config";

const mockedFetchCatalogProducts = vi.mocked(fetchCatalogProducts);

describe("robots.ts and sitemap.ts", () => {
  const originalSiteUrl = process.env.NEXT_PUBLIC_SITE_URL;

  beforeEach(() => {
    vi.clearAllMocks();
    process.env.NEXT_PUBLIC_SITE_URL = "https://clothes.example.com";
  });

  afterEach(() => {
    if (originalSiteUrl === undefined) {
      delete process.env.NEXT_PUBLIC_SITE_URL;
    } else {
      process.env.NEXT_PUBLIC_SITE_URL = originalSiteUrl;
    }
  });

  it("blocks private paths, excludes invoice/tracking from disallow, and advertises sitemap URL in robots.txt", () => {
    const config = robots();
    expect(config.sitemap).toBe("https://clothes.example.com/sitemap.xml");
    const rule = Array.isArray(config.rules) ? config.rules[0] : config.rules;
    expect(rule.disallow).toEqual(
      expect.arrayContaining([
        "/cart",
        "/checkout",
        "/login",
        "/profile",
        "/rider",
        "/wishlist",
        "/auth",
        "/api",
      ])
    );
    expect(rule.disallow).not.toContain("/invoice");
    expect(rule.disallow).not.toContain("/tracking");
  });

  it("omits legacy non-RFC-9309 host directive and caps responsive srcSet widths", () => {
    const config = robots();
    expect(config).not.toHaveProperty("host");
    expect(webNextConfig.images?.deviceSizes).toEqual([640, 828, 1080, 1280, 1920]);
    expect(webNextConfig.images?.imageSizes).toEqual([32, 48, 96, 180, 280, 384]);
  });

  it("sets X-Robots-Tag noindex headers for private and transactional routes", async () => {
    const headerEntries = (await webNextConfig.headers?.()) || [];
    const wishlistRule = headerEntries.find((entry) => entry.source === "/wishlist/:path*");
    const invoiceRule = headerEntries.find((entry) => entry.source === "/invoice/:path*");
    const trackingRule = headerEntries.find((entry) => entry.source === "/tracking/:path*");

    for (const rule of [wishlistRule, invoiceRule, trackingRule]) {
      expect(rule?.headers).toEqual(
        expect.arrayContaining([
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
        ])
      );
    }
  });

  it("generates dynamic sitemap entries for home, catalog, and active products with updatedAt", async () => {
    const updatedTimestamp = "2026-12-01T10:00:00Z";
    mockedFetchCatalogProducts.mockResolvedValueOnce([
      {
        id: 1,
        slug: "denim-jacket",
        title: "Denim Jacket",
        price: 85,
        stock: 10,
        thumbnail: "/a.webp",
        category: "Jackets",
        description: "",
        updatedAt: updatedTimestamp,
      },
      {
        id: 2,
        slug: "",
        title: "Canvas Tote",
        price: 24,
        stock: 5,
        thumbnail: "/b.webp",
        category: "Bags",
        description: "",
      },
    ]);

    const entries = await sitemap();
    const urls = entries.map((e) => e.url);
    expect(urls).toContain("https://clothes.example.com");
    expect(urls).toContain("https://clothes.example.com/catalog");
    expect(urls).toContain("https://clothes.example.com/products/denim-jacket");
    expect(urls).toContain("https://clothes.example.com/products/2");

    const jacketEntry = entries.find((e) => e.url === "https://clothes.example.com/products/denim-jacket");
    expect(jacketEntry?.lastModified).toEqual(new Date(updatedTimestamp));
  });

  it("degrades gracefully to static routes when product catalog is empty", async () => {
    mockedFetchCatalogProducts.mockResolvedValueOnce([]);
    const entries = await sitemap();
    expect(entries.map((e) => e.url)).toEqual([
      "https://clothes.example.com",
      "https://clothes.example.com/catalog",
      "https://clothes.example.com/about",
      "https://clothes.example.com/shipping-returns",
      "https://clothes.example.com/privacy",
      "https://clothes.example.com/terms",
    ]);
  });
});
