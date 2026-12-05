import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import type { Product } from "@/types";

vi.mock("@/lib/api", () => ({
  fetchProductDetail: vi.fn(),
  fetchCatalogProducts: vi.fn(),
}));

vi.mock("@/components/AddToCartButton", () => ({ default: () => null }));
vi.mock("@/components/CatalogClient", () => ({ default: () => null }));

import { fetchProductDetail } from "@/lib/api";
import { generateMetadata as generateProductMetadata } from "@/app/products/[id]/page";
import { generateMetadata as generateCatalogMetadata } from "@/app/catalog/page";

const mockedFetchProductDetail = vi.mocked(fetchProductDetail);

const mockProduct: Product = {
  id: 7,
  slug: "washed-linen-shirt",
  title: "Washed Linen Shirt",
  description: "Breathable stone-washed flax linen tailored for Phnom Penh heat.",
  price: 45,
  stock: 5,
  thumbnail: "/collection/rack-corduroy-shirt.webp",
  category: "Shirts",
  audience: "men",
  department: "clothing",
};

describe("product and catalog generateMetadata", () => {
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

  it("generates dynamic OG, Twitter, canonical, and product price meta tags", async () => {
    mockedFetchProductDetail.mockResolvedValueOnce(mockProduct);
    const meta = await generateProductMetadata({ params: Promise.resolve({ id: "7" }) });

    expect(meta.title).toBe("Washed Linen Shirt");
    expect(meta.alternates?.canonical).toBe("/products/washed-linen-shirt");
    expect(meta.openGraph?.title).toContain("Washed Linen Shirt");
    expect(meta.openGraph?.images).toEqual([
      {
        url: "https://clothes.example.com/collection/rack-corduroy-shirt.webp",
        alt: "Washed Linen Shirt",
      },
    ]);
    const twitter = meta.twitter as { card?: string; images?: string[] } | undefined;
    expect(twitter?.card).toBe("summary_large_image");
    expect(twitter?.images).toEqual([
      "https://clothes.example.com/collection/rack-corduroy-shirt.webp",
    ]);
    expect(meta.other?.["product:price:amount"]).toBe("45.00");
    expect(meta.other?.["product:price:currency"]).toBe("USD");
  });

  it("returns noindex metadata when product does not exist", async () => {
    mockedFetchProductDetail.mockResolvedValueOnce(null);
    const meta = await generateProductMetadata({ params: Promise.resolve({ id: "9999" }) });
    expect(meta.title).toBe("Product Not Found");
    expect(meta.robots).toEqual({ index: false, follow: false });
  });

  it("generates filter-aware catalog metadata with canonical and OG tags", async () => {
    const baseMeta = await generateCatalogMetadata({
      searchParams: Promise.resolve({}),
    });
    expect(baseMeta.title).toBe("All Products");
    expect(baseMeta.alternates?.canonical).toBe("/catalog");
    expect(baseMeta.openGraph?.url).toBe("/catalog");

    const menMeta = await generateCatalogMetadata({
      searchParams: Promise.resolve({ audience: "men", dept: "shoes" }),
    });
    expect(String(menMeta.title)).toContain("Men");
    expect(String(menMeta.title)).toContain("Shoes");
    expect(menMeta.alternates?.canonical).toBe("/catalog");
  });
});
