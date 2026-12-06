import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import type { Product } from "@/types";

vi.mock("@/lib/api", () => ({
  fetchProductDetail: vi.fn(),
  fetchCatalogProducts: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  notFound: vi.fn(() => {
    throw new Error("NEXT_NOT_FOUND");
  }),
  permanentRedirect: vi.fn((url: string) => {
    throw new Error(`NEXT_REDIRECT:${url}`);
  }),
}));

vi.mock("@/components/AddToCartButton", () => ({ default: () => null }));
vi.mock("@/components/CatalogClient", () => ({ default: () => null }));

import { permanentRedirect } from "next/navigation";
import { fetchProductDetail } from "@/lib/api";
import ProductPage, { generateMetadata as generateProductMetadata } from "@/app/products/[id]/page";
import ProductOpenGraphImage from "@/app/products/[id]/opengraph-image";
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
  department: "clothes",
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

  it("generates dynamic OG, Twitter, canonical, and product price/availability meta tags", async () => {
    mockedFetchProductDetail.mockResolvedValueOnce(mockProduct);
    const meta = await generateProductMetadata({ params: Promise.resolve({ id: "7" }) });

    expect(meta.title).toBe("Washed Linen Shirt");
    expect(meta.alternates?.canonical).toBe("/products/washed-linen-shirt");
    expect(meta.openGraph?.title).toContain("Washed Linen Shirt");
    expect(meta.openGraph?.locale).toBe("en_US");
    expect(meta.openGraph?.images).toEqual([
      {
        url: "https://clothes.example.com/products/washed-linen-shirt/opengraph-image",
        width: 1200,
        height: 630,
        type: "image/png",
        alt: "Washed Linen Shirt",
      },
    ]);
    const twitter = meta.twitter as {
      card?: string;
      images?: Array<{ url: string; alt?: string }>;
    } | undefined;
    expect(twitter?.card).toBe("summary_large_image");
    expect(twitter?.images).toEqual([
      {
        url: "https://clothes.example.com/products/washed-linen-shirt/opengraph-image",
        alt: "Washed Linen Shirt",
      },
    ]);
    expect(meta.other?.["product:price:amount"]).toBe("45.00");
    expect(meta.other?.["product:price:currency"]).toBe("USD");
    expect(meta.other?.["product:availability"]).toBe("instock");
    expect(meta.other?.["product:brand"]).toBe("Clothes™");

    mockedFetchProductDetail.mockResolvedValueOnce({ ...mockProduct, stock: 0 });
    const oosMeta = await generateProductMetadata({ params: Promise.resolve({ id: "7" }) });
    expect(oosMeta.other?.["product:availability"]).toBe("oos");
  });

  it("renders a 1200x630 PNG ImageResponse for product Open Graph card", async () => {
    mockedFetchProductDetail.mockResolvedValueOnce(mockProduct);
    const response = await ProductOpenGraphImage({ params: Promise.resolve({ id: "7" }) });
    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toContain("image/png");
  });

  it("returns noindex metadata when product does not exist", async () => {
    mockedFetchProductDetail.mockResolvedValueOnce(null);
    const meta = await generateProductMetadata({ params: Promise.resolve({ id: "9999" }) });
    expect(meta.title).toBe("Product Not Found");
    expect(meta.robots).toEqual({ index: false, follow: false });
  });

  it("generates filter-aware catalog metadata with canonical and query-preserving OG URL", async () => {
    const baseMeta = await generateCatalogMetadata({
      searchParams: Promise.resolve({}),
    });
    expect(baseMeta.title).toBe("All Products");
    expect(baseMeta.alternates?.canonical).toBe("/catalog");
    expect(baseMeta.openGraph?.url).toBe("/catalog");
    expect(baseMeta.openGraph?.locale).toBe("en_US");

    const menMeta = await generateCatalogMetadata({
      searchParams: Promise.resolve({ audience: "men", dept: "shoes" }),
    });
    expect(String(menMeta.title)).toContain("Men");
    expect(String(menMeta.title)).toContain("Shoes");
    expect(menMeta.alternates?.canonical).toBe("/catalog");
    expect(menMeta.openGraph?.url).toBe("/catalog?audience=men&dept=shoes");
    expect(menMeta.openGraph?.locale).toBe("en_US");
  });

  it("permanently redirects numeric product IDs to canonical slug URLs", async () => {
    mockedFetchProductDetail.mockResolvedValueOnce(mockProduct);
    await expect(
      ProductPage({ params: Promise.resolve({ id: "7" }) })
    ).rejects.toThrow("NEXT_REDIRECT:/products/washed-linen-shirt");
    expect(permanentRedirect).toHaveBeenCalledWith("/products/washed-linen-shirt");

    vi.clearAllMocks();
    mockedFetchProductDetail.mockResolvedValueOnce(mockProduct);
    const jsx = await ProductPage({ params: Promise.resolve({ id: "washed-linen-shirt" }) });
    expect(jsx).toBeTruthy();
    expect(permanentRedirect).not.toHaveBeenCalled();
  });
});
