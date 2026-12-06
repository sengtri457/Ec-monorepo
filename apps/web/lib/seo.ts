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
    "@type": ["Organization", "ClothingStore"],
    name: SITE_NAME,
    description: DEFAULT_DESCRIPTION,
    url: siteUrl,
    logo: `${siteUrl}/icon.png`,
    telephone: "+85512345678",
    email: "concierge@clothesbrand.com",
    sameAs: ["https://t.me/clothesconcierge"],
    address: {
      "@type": "PostalAddress",
      streetAddress: "Boeng Keng Kang 1 (BKK1)",
      addressLocality: "Phnom Penh",
      addressCountry: "KH",
    },
    contactPoint: {
      "@type": "ContactPoint",
      telephone: "+85512345678",
      contactType: "customer service",
      areaServed: "KH",
      availableLanguage: ["en", "km"],
    },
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
  const availability = inStock
    ? "https://schema.org/InStock"
    : "https://schema.org/OutOfStock";

  const imageSet = new Set<string>();
  if (product.thumbnail) {
    imageSet.add(absoluteUrl(product.thumbnail));
  }
  for (const img of product.images || []) {
    if (img.imageUrl) {
      imageSet.add(absoluteUrl(img.imageUrl));
    }
  }
  const images = imageSet.size > 0 ? Array.from(imageSet) : [absoluteUrl("/opengraph-image")];

  const shippingDetails = {
    "@type": "OfferShippingDetails",
    shippingRate: {
      "@type": "MonetaryAmount",
      value: "2.00",
      currency: "USD",
    },
    shippingDestination: {
      "@type": "DefinedRegion",
      addressCountry: "KH",
    },
    deliveryTime: {
      "@type": "ShippingDeliveryTime",
      handlingTime: {
        "@type": "QuantitativeValue",
        minValue: 0,
        maxValue: 1,
        unitCode: "DAY",
      },
      transitTime: {
        "@type": "QuantitativeValue",
        minValue: 0,
        maxValue: 2,
        unitCode: "DAY",
      },
    },
  };

  const hasMerchantReturnPolicy = {
    "@type": "MerchantReturnPolicy",
    applicableCountry: "KH",
    returnPolicyCategory: "https://schema.org/MerchantReturnFiniteReturnWindow",
    merchantReturnDays: 30,
    returnMethod: "https://schema.org/ReturnByMail",
    returnFees: "https://schema.org/FreeReturn",
  };

  const variantPrices = (product.variants || [])
    .map((v) => v.price)
    .filter((p): p is number => typeof p === "number" && Number.isFinite(p) && p >= 0);
  const minPrice = variantPrices.length > 0 ? Math.min(...variantPrices) : Number(product.price);
  const maxPrice = variantPrices.length > 0 ? Math.max(...variantPrices) : Number(product.price);

  const offers =
    variantPrices.length > 1 && minPrice !== maxPrice
      ? {
          "@type": "AggregateOffer",
          lowPrice: minPrice.toFixed(2),
          highPrice: maxPrice.toFixed(2),
          offerCount: variantPrices.length,
          priceCurrency: "USD",
          availability,
          itemCondition: "https://schema.org/NewCondition",
          url: productUrl,
          shippingDetails,
          hasMerchantReturnPolicy,
        }
      : {
          "@type": "Offer",
          price: Number(product.price).toFixed(2),
          priceCurrency: "USD",
          availability,
          itemCondition: "https://schema.org/NewCondition",
          url: productUrl,
          shippingDetails,
          hasMerchantReturnPolicy,
        };

  return {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.title,
    url: productUrl,
    description:
      product.description?.trim() ||
      `${product.title} - ${product.category || "Apparel"} by ${SITE_NAME}.`,
    image: images,
    category: product.category || "Apparel",
    ...(product.fabric?.trim() ? { material: product.fabric.trim() } : {}),
    sku: product.variants?.[0]?.sku || `CLO-${product.id}`,
    brand: {
      "@type": "Brand",
      name: SITE_NAME,
    },
    offers,
  };
}

export function buildCollectionPageJsonLd(
  title: string,
  path: string,
  products: Product[]
) {
  return {
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    name: title,
    url: absoluteUrl(path),
    mainEntity: {
      "@type": "ItemList",
      numberOfItems: products.length,
      itemListElement: products.slice(0, 24).map((product, idx) => ({
        "@type": "ListItem",
        position: idx + 1,
        name: product.title,
        url: absoluteUrl(getProductPath(product)),
      })),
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
