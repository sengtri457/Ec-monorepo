import type { Metadata } from "next";
import type { Product } from "@/types";

export const SITE_NAME = "Clothes™";
export const SITE_TAGLINE = "Accessible Conscious Luxury";
export const DEFAULT_DESCRIPTION =
  "Curated wardrobe essentials crafted from tactile sustainable fabrics and timeless silhouettes. Express Phnom Penh & nationwide Cambodia delivery with Bakong KHQR and COD.";

export const NO_INDEX_METADATA: Metadata = {
  robots: {
    index: false,
    follow: false,
  },
};

export function getSiteUrl(): string {
  const raw =
    process.env.SITE_URL?.trim() ||
    process.env.NEXT_PUBLIC_SITE_URL?.trim() ||
    "http://localhost:3000";
  return raw.replace(/\/+$/, "");
}

export function absoluteUrl(pathOrUrl: string): string {
  if (/^https?:\/\//i.test(pathOrUrl)) {
    return pathOrUrl;
  }
  const normalizedPath = pathOrUrl.startsWith("/") ? pathOrUrl : `/${pathOrUrl}`;
  return `${getSiteUrl()}${normalizedPath}`;
}

export function serializeJsonLd(data: Record<string, unknown>): string {
  // Escape '<' so untrusted product text cannot close the enclosing script tag.
  return JSON.stringify(data).replace(/</g, "\\u003c");
}

export function buildOrganizationJsonLd() {
  const siteUrl = getSiteUrl();
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: SITE_NAME,
    url: siteUrl,
    logo: `${siteUrl}/icon.png`,
  };
}

export function buildWebSiteJsonLd() {
  const siteUrl = getSiteUrl();
  return {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: SITE_NAME,
    url: siteUrl,
    potentialAction: {
      "@type": "SearchAction",
      target: `${siteUrl}/catalog?search={search_term_string}`,
      "query-input": "required name=search_term_string",
    },
  };
}

export function getProductPath(product: { id: number | string; slug?: string }): string {
  const slugOrId = product.slug?.trim() || String(product.id);
  return `/products/${encodeURIComponent(slugOrId)}`;
}

export function buildProductJsonLd(product: Product) {
  const productUrl = absoluteUrl(getProductPath(product));
  const inStock = (product.stock ?? 0) > 0;

  return {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.title,
    description:
      product.description?.trim() ||
      `${product.title} - ${product.category || "Apparel"} by ${SITE_NAME}.`,
    image: absoluteUrl(product.thumbnail || "/opengraph-image"),
    sku: product.variants?.[0]?.sku || `CLO-${product.id}`,
    brand: {
      "@type": "Brand",
      name: SITE_NAME,
    },
    offers: {
      "@type": "Offer",
      price: Number(product.price).toFixed(2),
      priceCurrency: "USD",
      availability: inStock
        ? "https://schema.org/InStock"
        : "https://schema.org/OutOfStock",
      url: productUrl,
    },
  };
}

export function buildBreadcrumbJsonLd(items: Array<{ name: string; path: string }>) {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((item, idx) => ({
      "@type": "ListItem",
      position: idx + 1,
      name: item.name,
      item: absoluteUrl(item.path),
    })),
  };
}
