import { describe, it, expect, beforeEach, afterEach } from "vitest";
import {
  getSiteUrl,
  absoluteUrl,
  buildProductJsonLd,
  buildOrganizationJsonLd,
  buildWebSiteJsonLd,
  buildBreadcrumbJsonLd,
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

  it("builds Product JSON-LD with USD offer and stock availability", () => {
    const ld = buildProductJsonLd(sampleProduct);
    expect(ld["@type"]).toBe("Product");
    expect(ld.name).toBe("Heavyweight Organic Tee");
    expect(ld.image).toBe("https://clothes.example.com/collection/rack-grey-hoodie.webp");
    expect(ld.offers.price).toBe("28.50");
    expect(ld.offers.priceCurrency).toBe("USD");
    expect(ld.offers.availability).toBe("https://schema.org/InStock");
    expect(ld.offers.url).toBe("https://clothes.example.com/products/heavyweight-organic-tee");

    const outOfStock = buildProductJsonLd({ ...sampleProduct, stock: 0 });
    expect(outOfStock.offers.availability).toBe("https://schema.org/OutOfStock");
  });

  it("builds Organization, WebSite, and BreadcrumbList JSON-LD and escapes script tags", () => {
    const org = buildOrganizationJsonLd();
    expect(org["@type"]).toBe("Organization");
    expect(org.url).toBe("https://clothes.example.com");

    const site = buildWebSiteJsonLd();
    expect(site["@type"]).toBe("WebSite");
    expect(site.potentialAction.target).toBe(
      "https://clothes.example.com/catalog?search={search_term_string}"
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
