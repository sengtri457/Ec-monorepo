import { describe, it, expect, beforeEach, afterEach } from "vitest";
import {
  getSiteUrl,
  absoluteUrl,
  buildProductJsonLd,
  buildOrganizationJsonLd,
  buildWebSiteJsonLd,
  buildBreadcrumbJsonLd,
  buildCollectionPageJsonLd,
  serializeJsonLd,
  NO_INDEX_METADATA,
} from "@/lib/seo";
import type { Product } from "@/types";

const sampleProduct: Product = {
  id: 42,
  slug: "heavyweight-organic-tee",
  title: "Heavyweight Organic Tee",
  description: "380 GSM organic cotton boxy tee.",
  price: 28.5,
  stock: 12,
  thumbnail: "/collection/rack-grey-hoodie.webp",
  category: "T-Shirts",
  audience: "men",
  department: "clothes",
};

describe("seo utilities", () => {
  const originalSiteUrl = process.env.NEXT_PUBLIC_SITE_URL;
  const originalRuntimeSiteUrl = process.env.SITE_URL;

  beforeEach(() => {
    delete process.env.SITE_URL;
    process.env.NEXT_PUBLIC_SITE_URL = "https://clothes.example.com/";
  });

  afterEach(() => {
    if (originalSiteUrl === undefined) {
      delete process.env.NEXT_PUBLIC_SITE_URL;
    } else {
      process.env.NEXT_PUBLIC_SITE_URL = originalSiteUrl;
    }
    if (originalRuntimeSiteUrl === undefined) {
      delete process.env.SITE_URL;
    } else {
      process.env.SITE_URL = originalRuntimeSiteUrl;
    }
  });

  it("normalizes trailing slash and prefers runtime SITE_URL over NEXT_PUBLIC_SITE_URL", () => {
    expect(getSiteUrl()).toBe("https://clothes.example.com");
    process.env.SITE_URL = "https://runtime.clothes.kh/";
    expect(getSiteUrl()).toBe("https://runtime.clothes.kh");
    expect(absoluteUrl("/products/42")).toBe("https://runtime.clothes.kh/products/42");
    expect(absoluteUrl("products/42")).toBe("https://runtime.clothes.kh/products/42");
    expect(absoluteUrl("https://cdn.example.com/img.webp")).toBe("https://cdn.example.com/img.webp");
  });

  it("builds Product JSON-LD with gallery images, merchant shipping/returns, and AggregateOffer for varied variants", () => {
    const ld = buildProductJsonLd({
      ...sampleProduct,
      fabric: "100% Organic Cotton",
      images: [
        { id: 1, imageUrl: "/collection/rack-grey-hoodie.webp", isPrimary: true },
        { id: 2, imageUrl: "/collection/ctrl-hoodie.webp", isPrimary: false },
      ],
    });
    expect(ld["@type"]).toBe("Product");
    expect(ld.name).toBe("Heavyweight Organic Tee");
    expect(ld.url).toBe("https://clothes.example.com/products/heavyweight-organic-tee");
    expect(ld.category).toBe("T-Shirts");
    expect(ld.material).toBe("100% Organic Cotton");
    expect(ld.image).toEqual([
      "https://clothes.example.com/collection/rack-grey-hoodie.webp",
      "https://clothes.example.com/collection/ctrl-hoodie.webp",
    ]);
    const singleOffer = ld.offers as Record<string, unknown>;
    expect(singleOffer["@type"]).toBe("Offer");
    expect(singleOffer.price).toBe("28.50");
    expect(singleOffer.priceCurrency).toBe("USD");
    expect(singleOffer.availability).toBe("https://schema.org/InStock");
    expect(singleOffer.itemCondition).toBe("https://schema.org/NewCondition");
    expect(singleOffer.url).toBe("https://clothes.example.com/products/heavyweight-organic-tee");
    expect(singleOffer.shippingDetails).toBeTruthy();
    expect((singleOffer.hasMerchantReturnPolicy as Record<string, unknown>)?.merchantReturnDays).toBe(30);

    const outOfStock = buildProductJsonLd({ ...sampleProduct, stock: 0 });
    expect((outOfStock.offers as Record<string, unknown>).availability).toBe("https://schema.org/OutOfStock");

    const multiPrice = buildProductJsonLd({
      ...sampleProduct,
      variants: [
        { id: 1, productId: 42, sku: "TEE-S", price: 28.5, stock: 4 },
        { id: 2, productId: 42, sku: "TEE-XL", price: 34, stock: 2 },
      ],
    });
    const aggOffer = multiPrice.offers as Record<string, unknown>;
    expect(aggOffer["@type"]).toBe("AggregateOffer");
    expect(aggOffer.lowPrice).toBe("28.50");
    expect(aggOffer.highPrice).toBe("34.00");
    expect(aggOffer.offerCount).toBe(2);
  });

  it("builds Organization/ClothingStore, WebSite, CollectionPage, and BreadcrumbList JSON-LD and escapes script tags", () => {
    const org = buildOrganizationJsonLd();
    expect(org["@type"]).toEqual(["Organization", "ClothingStore"]);
    expect(org.url).toBe("https://clothes.example.com");
    expect(org.address.addressLocality).toBe("Phnom Penh");
    expect(org.address.addressCountry).toBe("KH");
    expect(org.contactPoint.telephone).toBe("+85512345678");
    expect(org.sameAs).toContain("https://t.me/clothesconcierge");

    const site = buildWebSiteJsonLd();
    expect(site["@type"]).toBe("WebSite");
    expect(site.potentialAction.target).toBe(
      "https://clothes.example.com/catalog?search={search_term_string}"
    );

    const collection = buildCollectionPageJsonLd("Men's Apparel", "/catalog?audience=men", [sampleProduct]);
    expect(collection["@type"]).toBe("CollectionPage");
    expect(collection.url).toBe("https://clothes.example.com/catalog?audience=men");
    expect(collection.mainEntity["@type"]).toBe("ItemList");
    expect(collection.mainEntity.itemListElement[0].url).toBe(
      "https://clothes.example.com/products/heavyweight-organic-tee"
    );

    const crumbs = buildBreadcrumbJsonLd([
      { name: "Home", path: "/" },
      { name: "Catalog", path: "/catalog" },
    ]);
    expect(crumbs.itemListElement).toHaveLength(2);
    expect(crumbs.itemListElement[1].position).toBe(2);
    expect(crumbs.itemListElement[1].item).toBe("https://clothes.example.com/catalog");

    const safe = serializeJsonLd({ note: "</script><script>alert(1)</script>" });
    expect(safe).not.toContain("</script>");
    expect(safe).toContain("\\u003c/script>");
  });

  it("exposes strict noindex robots metadata for private pages", () => {
    expect(NO_INDEX_METADATA.robots).toEqual({ index: false, follow: false });
  });
});
