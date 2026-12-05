# SEO, Open Graph, New-Order Notifications & Bakong KHQR Implementation Plan

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Goal:** Deliver production-ready SEO, Open Graph/Twitter Cards, Admin New-Order Notifications (Telegram + live Admin Bell dropdown), and live NBC Bakong KHQR MD5 verification with server-backed QR expiry/refresh across `ec-monorepo`.

**Architecture:** Implement Option A strictly within the existing monorepo boundaries: native Next.js 16 Metadata API + JSON-LD in `apps/web` and `noindex` in `apps/admin`; idempotent `ADMIN_IN_APP` + `TELEGRAM` notifications in `notification-service` triggered by `order-service` and polled by `apps/admin`; and a `BakongOpenAPIProvider` in `payment-service` wired to status polling, QR refresh rotation, and hardened `apps/web` checkout UX. All code strictly follows TDD and `antislop-code` comment hygiene.

**Tech Stack:** Django 6.1+, Django REST Framework 3.15+, PostgreSQL 16 / SQLite (tests), Next.js 16.4, React 19.3, TypeScript 5, Tailwind CSS v4, Pytest, Vitest 5, Ruff, Turborepo.

**Design Doc:** `docs/plans/2026-12-05-seo-og-notifications-khqr-design.md`

---

## Phase 1: SEO & Open Graph (`apps/web`, `apps/admin`)

### Task 83: Centralized SEO & JSON-LD Utilities (`apps/web`)

**Files:**
- Create: `apps/web/lib/seo.ts`
- Create: `apps/web/components/JsonLd.tsx`
- Test: `apps/web/__tests__/seo.test.ts`

**Step 1: Write the failing tests**

Create `apps/web/__tests__/seo.test.ts`:

```ts
import { describe, it, expect, beforeEach, afterEach } from "vitest";
import {
  getSiteUrl,
  absoluteUrl,
  buildProductJsonLd,
  buildOrganizationJsonLd,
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
  department: "clothing",
};

describe("seo utilities", () => {
  const originalSiteUrl = process.env.NEXT_PUBLIC_SITE_URL;

  beforeEach(() => {
    process.env.NEXT_PUBLIC_SITE_URL = "https://clothes.example.com/";
  });

  afterEach(() => {
    if (originalSiteUrl === undefined) {
      delete process.env.NEXT_PUBLIC_SITE_URL;
    } else {
      process.env.NEXT_PUBLIC_SITE_URL = originalSiteUrl;
    }
  });

  it("normalizes trailing slash from NEXT_PUBLIC_SITE_URL", () => {
    expect(getSiteUrl()).toBe("https://clothes.example.com");
    expect(absoluteUrl("/products/42")).toBe("https://clothes.example.com/products/42");
    expect(absoluteUrl("https://cdn.example.com/img.webp")).toBe("https://cdn.example.com/img.webp");
  });

  it("builds Product JSON-LD with USD offer and availability", () => {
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

  it("builds Organization and BreadcrumbList JSON-LD and escapes script tags", () => {
    const org = buildOrganizationJsonLd();
    expect(org["@type"]).toBe("Organization");
    expect(org.url).toBe("https://clothes.example.com");

    const crumbs = buildBreadcrumbJsonLd([
      { name: "Home", path: "/" },
      { name: "Catalog", path: "/catalog" },
    ]);
    expect(crumbs.itemListElement).toHaveLength(2);
    expect(crumbs.itemListElement[1].position).toBe(2);

    const safe = serializeJsonLd({ note: "</script><script>alert(1)</script>" });
    expect(safe).not.toContain("</script>");
    expect(safe).toContain("\\u003c/script>");
  });

  it("exposes strict noindex robots metadata for private pages", () => {
    expect(NO_INDEX_METADATA.robots).toEqual({ index: false, follow: false });
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test -- __tests__/seo.test.ts`
Expected: FAIL with module not found `@/lib/seo`.

**Step 3: Write minimal implementation**

Create `apps/web/lib/seo.ts`:

```ts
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
  const raw = process.env.NEXT_PUBLIC_SITE_URL?.trim() || "http://localhost:3000";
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

export function buildProductJsonLd(product: Product) {
  const slugOrId = product.slug || String(product.id);
  const productUrl = absoluteUrl(`/products/${slugOrId}`);
  const inStock = (product.stock ?? 0) > 0;

  return {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.title,
    description:
      product.description?.trim() ||
      `${product.title} — ${product.category || "Apparel"} by ${SITE_NAME}.`,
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
```

Create `apps/web/components/JsonLd.tsx`:

```tsx
import { serializeJsonLd } from "@/lib/seo";

export default function JsonLd({ data }: { data: Record<string, unknown> }) {
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: serializeJsonLd(data) }}
    />
  );
}
```

**Step 4: Run test to verify it passes**

Run: `pnpm --filter web test -- __tests__/seo.test.ts`
Expected: PASS (4/4 tests green).

**Step 5: Commit**

```bash
git add apps/web/lib/seo.ts apps/web/components/JsonLd.tsx apps/web/__tests__/seo.test.ts
git commit -m "feat(web): add centralized SEO helpers and JSON-LD builders"
```

---

### Task 84: Root Metadata, Generated OG Image, Home JSON-LD & Private/Admin `noindex`

**Files:**
- Modify: `apps/web/app/layout.tsx:27-38`
- Modify: `apps/web/app/page.tsx:1-20`
- Create: `apps/web/app/opengraph-image.tsx`
- Create: `apps/web/app/cart/layout.tsx`
- Create: `apps/web/app/checkout/layout.tsx`
- Create: `apps/web/app/login/layout.tsx`
- Create: `apps/web/app/profile/layout.tsx`
- Create: `apps/web/app/rider/layout.tsx`
- Create: `apps/web/app/tracking/layout.tsx`
- Create: `apps/web/app/auth/layout.tsx`
- Modify: `apps/web/app/invoice/[orderId]/page.tsx`
- Modify: `apps/web/app/tracking/[trackingNumber]/page.tsx`
- Modify: `apps/admin/app/layout.tsx:5-8`
- Test: `apps/web/__tests__/seo.test.ts`

**Step 1: Write the failing test**

Append to `apps/web/__tests__/seo.test.ts`:

```ts
import { metadata as rootMetadata } from "@/app/layout";

describe("root metadata contract", () => {
  it("defines metadataBase, title template, OpenGraph, and Twitter card", () => {
    expect(rootMetadata.metadataBase).toBeInstanceOf(URL);
    expect(rootMetadata.openGraph?.siteName).toBe("Clothes™");
    expect(rootMetadata.openGraph?.images).toBeTruthy();
    expect(rootMetadata.twitter?.card).toBe("summary_large_image");
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test -- __tests__/seo.test.ts`
Expected: FAIL because `rootMetadata.metadataBase`, `openGraph`, and `twitter` are undefined.

**Step 3: Write minimal implementation**

Update `apps/web/app/layout.tsx` metadata export:

```ts
import { DEFAULT_DESCRIPTION, getSiteUrl, SITE_NAME, SITE_TAGLINE } from "@/lib/seo";

export const metadata: Metadata = {
  metadataBase: new URL(getSiteUrl()),
  title: {
    default: `${SITE_NAME} ${SITE_TAGLINE} | Minimalism in Everyday Wear`,
    template: `%s | ${SITE_NAME}`,
  },
  description: DEFAULT_DESCRIPTION,
  alternates: {
    canonical: "/",
  },
  openGraph: {
    type: "website",
    locale: "en_US",
    url: "/",
    siteName: SITE_NAME,
    title: `${SITE_NAME} — ${SITE_TAGLINE}`,
    description: DEFAULT_DESCRIPTION,
    images: [
      {
        url: "/opengraph-image",
        width: 1200,
        height: 630,
        alt: `${SITE_NAME} — ${SITE_TAGLINE}`,
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: `${SITE_NAME} — ${SITE_TAGLINE}`,
    description: DEFAULT_DESCRIPTION,
    images: ["/opengraph-image"],
  },
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/icon.png", type: "image/png", sizes: "512x512" },
    ],
    apple: "/apple-icon.png",
  },
};
```

Create `apps/web/app/opengraph-image.tsx`:

```tsx
import { ImageResponse } from "next/og";

export const alt = "Clothes™ — Accessible Conscious Luxury";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "72px",
          backgroundColor: "#F6F3EE",
          color: "#141414",
          border: "12px solid #141414",
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ fontSize: 22, letterSpacing: "0.24em", textTransform: "uppercase" }}>
          Phnom Penh · Cambodia Express Delivery
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
          <div style={{ fontSize: 84, fontWeight: 800, lineHeight: 1.05 }}>Clothes™</div>
          <div style={{ fontSize: 34, color: "#4A4A4A" }}>
            Accessible Conscious Luxury — Minimalist Everyday Essentials
          </div>
        </div>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            fontSize: 22,
            borderTop: "2px solid #141414",
            paddingTop: "24px",
          }}
        >
          <span>100% Organic Cotton &amp; Natural Linen</span>
          <span>Bakong KHQR · Cash on Delivery</span>
        </div>
      </div>
    ),
    { ...size }
  );
}
```

In `apps/web/app/page.tsx`, render `<JsonLd data={buildOrganizationJsonLd()} />` and `<JsonLd data={buildWebSiteJsonLd()} />` inside the top-level container.

Add server `layout.tsx` files for `/cart`, `/checkout`, `/login`, `/profile`, `/rider`, `/tracking`, and `/auth` exporting `NO_INDEX_METADATA` (example for `apps/web/app/checkout/layout.tsx`):

```tsx
import type { Metadata } from "next";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Checkout",
  ...NO_INDEX_METADATA,
};

export default function CheckoutLayout({ children }: { children: React.ReactNode }) {
  return children;
}
```

Export `export const metadata: Metadata = { title: "Order Invoice", ...NO_INDEX_METADATA };` in `apps/web/app/invoice/[orderId]/page.tsx` and `title: "Live Order Tracking"` in `apps/web/app/tracking/[trackingNumber]/page.tsx`.

Update `apps/admin/app/layout.tsx`:

```ts
export const metadata: Metadata = {
  title: "Clothes EC - Admin Dashboard",
  description: "Administrative console for managing stock inventory, orders and products.",
  robots: { index: false, follow: false },
};
```

**Step 4: Run tests and typecheck to verify pass**

Run: `pnpm --filter web test -- __tests__/seo.test.ts; pnpm typecheck`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/web/app apps/web/__tests__/seo.test.ts apps/admin/app/layout.tsx
git commit -m "feat(seo): add root OG/Twitter metadata, OG image, home JSON-LD, and noindex guards"
```

---

### Task 85: Dynamic Product & Catalog Metadata (`generateMetadata` + Product JSON-LD)

**Files:**
- Modify: `apps/web/app/products/[id]/page.tsx`
- Modify: `apps/web/app/catalog/page.tsx`
- Test: `apps/web/__tests__/product-metadata.test.ts`

**Step 1: Write the failing tests**

Create `apps/web/__tests__/product-metadata.test.ts`:

```ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import type { Product } from "@/types";

vi.mock("@/lib/api", () => ({
  fetchProductDetail: vi.fn(),
  fetchCatalogProducts: vi.fn(),
}));

import { fetchProductDetail } from "@/lib/api";
import { generateMetadata as generateProductMetadata } from "@/app/products/[id]/page";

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

describe("product page generateMetadata", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    process.env.NEXT_PUBLIC_SITE_URL = "https://clothes.example.com";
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
    expect(meta.other?.["product:price:amount"]).toBe("45.00");
    expect(meta.other?.["product:price:currency"]).toBe("USD");
  });

  it("returns noindex metadata when product does not exist", async () => {
    mockedFetchProductDetail.mockResolvedValueOnce(null);
    const meta = await generateProductMetadata({ params: Promise.resolve({ id: "9999" }) });
    expect(meta.title).toBe("Product Not Found");
    expect(meta.robots).toEqual({ index: false, follow: false });
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test -- __tests__/product-metadata.test.ts`
Expected: FAIL because `generateMetadata` is not exported from `apps/web/app/products/[id]/page.tsx`.

**Step 3: Write minimal implementation**

Update `apps/web/app/products/[id]/page.tsx`:
- Wrap `fetchProductDetail` in React `cache()` so `generateMetadata` and `ProductPage` share a single upstream request per render.
- Export `generateMetadata({ params })` returning `title`, `description`, `alternates.canonical`, `openGraph`, `twitter`, and `other` (`product:price:amount`, `product:price:currency`), or `NO_INDEX_METADATA` on missing product.
- Render `<JsonLd data={buildProductJsonLd(product)} />` and `<JsonLd data={buildBreadcrumbJsonLd([...])} />` inside `ProductPage`.

Update `apps/web/app/catalog/page.tsx`:
- Replace static `metadata` with `generateMetadata({ searchParams })` supporting `audience` (`men`/`women`) and `dept` (`shoes`/`accessories`/`clothing`), setting canonical `/catalog`, `openGraph`, and `twitter` metadata.

**Step 4: Run test to verify it passes**

Run: `pnpm --filter web test -- __tests__/product-metadata.test.ts`
Expected: PASS (2/2 tests green).

**Step 5: Commit**

```bash
git add apps/web/app/products/[id]/page.tsx apps/web/app/catalog/page.tsx apps/web/__tests__/product-metadata.test.ts
git commit -m "feat(seo): add dynamic product and catalog metadata with OG tags and Product JSON-LD"
```

---

### Task 86: Dynamic `robots.ts` & `sitemap.ts` (`apps/web`)

**Files:**
- Create: `apps/web/app/robots.ts`
- Create: `apps/web/app/sitemap.ts`
- Test: `apps/web/__tests__/crawl-routes.test.ts`

**Step 1: Write the failing tests**

Create `apps/web/__tests__/crawl-routes.test.ts`:

```ts
import { describe, it, expect, vi, beforeEach } from "vitest";

vi.mock("@/lib/api", () => ({
  fetchCatalogProducts: vi.fn(),
}));

import { fetchCatalogProducts } from "@/lib/api";
import robots from "@/app/robots";
import sitemap from "@/app/sitemap";

const mockedFetchCatalogProducts = vi.mocked(fetchCatalogProducts);

describe("robots.ts and sitemap.ts", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    process.env.NEXT_PUBLIC_SITE_URL = "https://clothes.example.com";
  });

  it("blocks private paths and advertises sitemap URL in robots.txt", () => {
    const config = robots();
    expect(config.sitemap).toBe("https://clothes.example.com/sitemap.xml");
    const rule = Array.isArray(config.rules) ? config.rules[0] : config.rules;
    expect(rule.disallow).toEqual(
      expect.arrayContaining(["/cart", "/checkout", "/login", "/profile", "/invoice", "/rider", "/auth"])
    );
  });

  it("generates dynamic sitemap entries for home, catalog, and active products", async () => {
    mockedFetchCatalogProducts.mockResolvedValueOnce([
      { id: 1, slug: "denim-jacket", title: "Denim Jacket", price: 85, thumbnail: "/a.webp", category: "Jackets", description: "" },
      { id: 2, slug: "", title: "Canvas Tote", price: 24, thumbnail: "/b.webp", category: "Bags", description: "" },
    ]);

    const entries = await sitemap();
    const urls = entries.map((e) => e.url);
    expect(urls).toContain("https://clothes.example.com");
    expect(urls).toContain("https://clothes.example.com/catalog");
    expect(urls).toContain("https://clothes.example.com/products/denim-jacket");
    expect(urls).toContain("https://clothes.example.com/products/2");
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test -- __tests__/crawl-routes.test.ts`
Expected: FAIL with missing modules `@/app/robots` and `@/app/sitemap`.

**Step 3: Write minimal implementation**

Create `apps/web/app/robots.ts`:

```ts
import type { MetadataRoute } from "next";
import { getSiteUrl } from "@/lib/seo";

export default function robots(): MetadataRoute.Robots {
  const siteUrl = getSiteUrl();
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/catalog", "/products/"],
        disallow: [
          "/cart",
          "/checkout",
          "/login",
          "/profile",
          "/invoice",
          "/rider",
          "/tracking",
          "/auth",
          "/api",
        ],
      },
    ],
    sitemap: `${siteUrl}/sitemap.xml`,
    host: siteUrl,
  };
}
```

Create `apps/web/app/sitemap.ts`:

```ts
import type { MetadataRoute } from "next";
import { fetchCatalogProducts } from "@/lib/api";
import { getSiteUrl } from "@/lib/seo";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const siteUrl = getSiteUrl();
  const now = new Date();

  const staticEntries: MetadataRoute.Sitemap = [
    { url: siteUrl, lastModified: now, changeFrequency: "daily", priority: 1.0 },
    { url: `${siteUrl}/catalog`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
  ];

  const products = await fetchCatalogProducts();
  const productEntries: MetadataRoute.Sitemap = products.map((product) => ({
    url: `${siteUrl}/products/${encodeURIComponent(product.slug || String(product.id))}`,
    lastModified: now,
    changeFrequency: "weekly",
    priority: 0.8,
  }));

  return [...staticEntries, ...productEntries];
}
```

**Step 4: Run test to verify it passes**

Run: `pnpm --filter web test -- __tests__/crawl-routes.test.ts`
Expected: PASS (2/2 tests green).

**Step 5: Commit**

```bash
git add apps/web/app/robots.ts apps/web/app/sitemap.ts apps/web/__tests__/crawl-routes.test.ts
git commit -m "feat(seo): add dynamic robots.txt and sitemap.xml routes"
```

---

## Phase 2: New-Order Notifications (`notification-service`, `order-service`, `apps/admin`)

### Task 87: `notification-service` Idempotency, `ADMIN_IN_APP` Channel & Read/Unread API

**Files:**
- Modify: `backend/services/notification-service/apps/notifications/models.py`
- Modify: `backend/services/notification-service/apps/notifications/serializers.py`
- Modify: `backend/services/notification-service/apps/notifications/views.py`
- Modify: `backend/services/notification-service/apps/notifications/urls.py`
- Create: `backend/services/notification-service/apps/notifications/migrations/0002_notification_admin_feed_fields.py`
- Test: `backend/services/notification-service/tests/test_notification_service.py`

**Step 1: Write the failing tests**

Append to `backend/services/notification-service/tests/test_notification_service.py`:

```python
def test_internal_notification_deduplicates_by_idempotency_key(api_client):
    payload = {
        "order_id": "11111111-1111-1111-1111-111111111111",
        "order_number": "CLO-20261205-AB12CD",
        "channel": "ADMIN_IN_APP",
        "event_type": "NEW_ORDER_COD",
        "idempotency_key": "admin-inapp:NEW_ORDER_COD:11111111-1111-1111-1111-111111111111",  # gitleaks:allow
        "recipient": "admin-dashboard",
        "subject": "New COD Order CLO-20261205-AB12CD",
        "message": "Sophea ordered 2 items ($56.00).",
        "metadata": {"total_usd": "56.00", "payment_method": "COD"},
    }
    headers = {"HTTP_X_INTERNAL_SERVICE_KEY": "ec-internal-shared-secret-key-2026"}  # gitleaks:allow
    r1 = api_client.post("/internal/notifications/", payload, format="json", **headers)
    r2 = api_client.post("/internal/notifications/", payload, format="json", **headers)

    assert r1.status_code == status.HTTP_201_CREATED
    assert r2.status_code == status.HTTP_200_OK
    assert r1.json()["id"] == r2.json()["id"]
    assert r1.json()["status"] == "SENT"
    assert r1.json()["is_read"] is False


def test_admin_can_poll_unread_count_and_mark_notifications_read(api_client, staff_jwt_headers):
    headers = {"HTTP_X_INTERNAL_SERVICE_KEY": "ec-internal-shared-secret-key-2026"}  # gitleaks:allow
    created = api_client.post(
        "/internal/notifications/",
        {
            "order_number": "CLO-20261205-EF34GH",
            "channel": "ADMIN_IN_APP",
            "event_type": "ORDER_PAID",
            "recipient": "admin-dashboard",
            "subject": "KHQR Paid CLO-20261205-EF34GH",
            "message": "Payment confirmed ($42.00).",
        },
        format="json",
        **headers,
    ).json()

    count_res = api_client.get("/api/v1/notifications/unread-count/", **staff_jwt_headers)
    assert count_res.status_code == status.HTTP_200_OK
    assert count_res.json()["unread_count"] == 1

    read_res = api_client.patch(f"/api/v1/notifications/{created['id']}/read/", **staff_jwt_headers)
    assert read_res.status_code == status.HTTP_200_OK
    assert read_res.json()["is_read"] is True

    count_after = api_client.get("/api/v1/notifications/unread-count/", **staff_jwt_headers)
    assert count_after.json()["unread_count"] == 0
```

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/notification-service; python -m pytest -v; Pop-Location`
Expected: FAIL because `ADMIN_IN_APP`, `idempotency_key`, `is_read`, and `/unread-count/` do not exist yet.

**Step 3: Write minimal implementation**

- Update `Notification` in `models.py`:
  - Add `('ADMIN_IN_APP', 'Admin Dashboard')` to `CHANNEL_CHOICES`.
  - Add `order_number`, `event_type`, `idempotency_key` (`unique=True, null=True, blank=True`), `is_read` (`default=False`), `read_at`, and `metadata` (`JSONField(default=dict, blank=True)`).
  - Run `TESTING=True python -B manage.py makemigrations notifications -n notification_admin_feed_fields`.
- Update `NotificationInputSerializer` and `NotificationSerializer` in `serializers.py` to expose the new fields.
- Update `CreateNotificationView` in `views.py`:
  - Look up existing `Notification` by `idempotency_key` (catching `IntegrityError` for race safety) and return `200 OK` if found.
  - In `_dispatch_notification()`, treat `ADMIN_IN_APP` as a persisted in-app delivery (no external HTTP call).
- Update `_scoped_notification_queryset()` to support `?channel=`, `?event_type=`, and `?unread_only=true`.
- Add `NotificationUnreadCountView`, `NotificationMarkReadView` (`PATCH /api/v1/notifications/<uuid:id>/read/`), and `NotificationMarkAllReadView` (`POST /api/v1/notifications/mark-all-read/`), restricting non-staff users to their own `user_id` notifications.

**Step 4: Run tests and migration check to verify pass**

Run: `Push-Location backend/services/notification-service; python -m pytest -v; $env:TESTING="True"; python -B manage.py makemigrations --check --dry-run; Pop-Location`
Expected: PASS and `No changes detected`.

**Step 5: Commit**

```bash
git add backend/services/notification-service
git commit -m "feat(notification-service): add idempotency, ADMIN_IN_APP channel, and read-state APIs"
```

---

### Task 88: `order-service` Admin New-Order Telegram & Dashboard Dispatch Hooks

**Files:**
- Modify: `backend/services/order-service/apps/orders/client.py`
- Modify: `backend/services/order-service/apps/orders/views.py`
- Test: `backend/services/order-service/tests/test_order_service.py`

**Step 1: Write the failing tests**

Append to `backend/services/order-service/tests/test_order_service.py`:

```python
@patch("apps.orders.client.NotificationServiceClient.notify_admin_new_order")
@patch("apps.orders.client.ProductServiceClient.confirm_stock", return_value=True)
@patch("apps.orders.client.ProductServiceClient.reserve_stock")
def test_cod_checkout_triggers_admin_new_order_notification(mock_reserve, mock_confirm, mock_notify, api_client):
    mock_reserve.return_value = {
        "id": "22222222-2222-2222-2222-222222222222",
        "items": [{"variant_id": 10, "unit_price": "25.00", "product_title": "Linen Tee", "sku": "LIN-M"}],
    }
    res = api_client.post(
        "/api/v1/orders/checkout/",
        {
            "name": "Dara",
            "email": "dara@example.com",
            "phone": "012345678",
            "city_province": "Phnom Penh",
            "street_address": "St 310",
            "payment_method": "COD",
            "items": [{"variant_id": 10, "quantity": 1}],
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    mock_notify.assert_called_once()
    _, kwargs = mock_notify.call_args
    assert kwargs["payment_method"] == "COD"
    assert kwargs["event_type"] == "NEW_ORDER_COD"
```

Also add a test verifying KHQR checkout triggers `event_type="NEW_ORDER_PLACED"` and `InternalOrderStatusUpdateView` (`payment_status="PAID"`) triggers `event_type="ORDER_PAID"`.

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/order-service; python -m pytest tests/test_order_service.py -k admin_new_order -v; Pop-Location`
Expected: FAIL because `NotificationServiceClient.notify_admin_new_order` does not exist.

**Step 3: Write minimal implementation**

In `backend/services/order-service/apps/orders/client.py`, add `notify_admin_new_order()` to `NotificationServiceClient`:

```python
    @classmethod
    def notify_admin_new_order(
        cls,
        order,
        payment_method: str = "KHQR",
        event_type: str = "NEW_ORDER_PLACED",
        timeout: int = 5,
    ) -> bool:
        url = f"{NOTIFICATION_SERVICE_URL.rstrip('/')}/internal/notifications/"
        item_count = order.items.count()
        label_map = {
            "NEW_ORDER_COD": "New COD Order",
            "NEW_ORDER_PLACED": "New Order Placed",
            "ORDER_PAID": "Order Paid (KHQR)",
        }
        headline = label_map.get(event_type, "New Order")
        subject = f"{headline} — {order.order_number}"
        summary = (
            f"Order: {order.order_number}\n"
            f"Customer: {order.customer_name} ({order.customer_phone})\n"
            f"Payment: {payment_method} ({order.payment_status})\n"
            f"Location: {order.city_province}\n"
            f"Items: {item_count} | Total: ${order.total_usd} USD"
        )
        metadata = {
            "customer_name": order.customer_name,
            "customer_phone": order.customer_phone,
            "city_province": order.city_province,
            "total_usd": str(order.total_usd),
            "payment_method": payment_method,
            "payment_status": order.payment_status,
            "item_count": item_count,
        }

        dispatched_any = False
        for channel, recipient, prefix in (
            ("ADMIN_IN_APP", "admin-dashboard", "admin-inapp"),
            ("TELEGRAM", "admin-telegram", "admin-tg"),
        ):
            payload = {
                "order_id": str(order.id),
                "order_number": order.order_number,
                "channel": channel,
                "event_type": event_type,
                "idempotency_key": f"{prefix}:{event_type}:{order.id}",
                "recipient": recipient,
                "subject": subject,
                "message": summary,
                "metadata": metadata,
            }
            try:
                response = requests.post(url, json=payload, headers=get_internal_headers(), timeout=timeout)
                if response.status_code in (200, 201):
                    dispatched_any = True
            except requests.RequestException as exc:
                logger.warning("Failed to dispatch %s alert for %s: %s", channel, order.order_number, exc)
        return dispatched_any
```

Wire calls in `backend/services/order-service/apps/orders/views.py`:
- In `CheckoutView.post()`: after COD confirmation/shipment, call `NotificationServiceClient.notify_admin_new_order(order, payment_method="COD", event_type="NEW_ORDER_COD")`; else call `NotificationServiceClient.notify_admin_new_order(order, payment_method=pay_method, event_type="NEW_ORDER_PLACED")`.
- In `InternalOrderStatusUpdateView.patch()` and `AdminOrderDetailView.patch()`: alongside `send_order_confirmation(order)` on `PAID`, call `NotificationServiceClient.notify_admin_new_order(order, payment_method="KHQR", event_type="ORDER_PAID")`.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/order-service; python -m pytest -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service
git commit -m "feat(order-service): dispatch idempotent admin Telegram and dashboard alerts on new orders"
```

---

### Task 89: `apps/admin` Live `NotificationBell` Dropdown & Notifications API Client

**Files:**
- Create: `apps/admin/lib/api/notificationsApi.ts`
- Create: `apps/admin/components/NotificationBell.tsx`
- Modify: `apps/admin/components/AdminHeader.tsx:169-178`
- Test: `apps/admin/__tests__/NotificationBell.test.tsx`

**Step 1: Write the failing tests**

Create `apps/admin/__tests__/NotificationBell.test.tsx`:

```tsx
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

vi.mock("@/lib/api/notificationsApi", () => ({
  fetchAdminNotifications: vi.fn(),
  markNotificationRead: vi.fn(),
  markAllNotificationsRead: vi.fn(),
}));

import {
  fetchAdminNotifications,
  markNotificationRead,
  markAllNotificationsRead,
} from "@/lib/api/notificationsApi";
import NotificationBell from "@/components/NotificationBell";

const mockFetch = vi.mocked(fetchAdminNotifications);
const mockMarkRead = vi.mocked(markNotificationRead);
const mockMarkAll = vi.mocked(markAllNotificationsRead);

describe("NotificationBell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders unread badge, lists order alerts, and marks item read on click", async () => {
    mockFetch.mockResolvedValue({
      results: [
        {
          id: "notif-1",
          order_id: "ord-uuid-1",
          order_number: "CLO-20261205-AB12CD",
          channel: "ADMIN_IN_APP",
          event_type: "NEW_ORDER_COD",
          subject: "New COD Order — CLO-20261205-AB12CD",
          message: "Sophea ordered 2 items ($56.00).",
          is_read: false,
          created_at: new Date().toISOString(),
          metadata: { customer_name: "Sophea", total_usd: "56.00", payment_method: "COD" },
        },
      ],
      count: 1,
    });
    mockMarkRead.mockResolvedValueOnce({ id: "notif-1", is_read: true } as never);
    mockMarkAll.mockResolvedValueOnce({ updated: 1 });

    render(<NotificationBell />);

    await waitFor(() => {
      expect(screen.getByText("1")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /view notifications/i }));
    const orderLink = await screen.findByRole("link", { name: /CLO-20261205-AB12CD/i });
    expect(orderLink.getAttribute("href")).toBe("/orders/CLO-20261205-AB12CD");

    fireEvent.click(orderLink);
    await waitFor(() => {
      expect(mockMarkRead).toHaveBeenCalledWith("notif-1");
    });
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter admin test -- __tests__/NotificationBell.test.tsx`
Expected: FAIL with missing modules `@/lib/api/notificationsApi` and `@/components/NotificationBell`.

**Step 3: Write minimal implementation**

Create `apps/admin/lib/api/notificationsApi.ts`:

```ts
import { adminApiClient } from "@/lib/adminApiClient";

export interface AdminNotification {
  id: string;
  order_id?: string | null;
  order_number?: string;
  channel: string;
  event_type?: string;
  subject: string;
  message: string;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
  metadata?: {
    customer_name?: string;
    total_usd?: string;
    payment_method?: string;
    item_count?: number;
  };
}

export interface NotificationListResponse {
  count: number;
  results: AdminNotification[];
}

export async function fetchAdminNotifications(unreadOnly = false): Promise<NotificationListResponse> {
  const data = await adminApiClient<NotificationListResponse | AdminNotification[]>("/notifications/", {
    params: {
      channel: "ADMIN_IN_APP",
      unread_only: unreadOnly ? "true" : undefined,
    },
  });
  if (Array.isArray(data)) {
    return { count: data.length, results: data };
  }
  return data;
}

export async function markNotificationRead(id: string): Promise<AdminNotification> {
  return adminApiClient<AdminNotification>(`/notifications/${id}/read/`, {
    method: "PATCH",
  });
}

export async function markAllNotificationsRead(): Promise<{ updated: number }> {
  return adminApiClient<{ updated: number }>("/notifications/mark-all-read/", {
    method: "POST",
  });
}
```

Create `apps/admin/components/NotificationBell.tsx` with:
- Initial fetch + 20-second polling interval guarded by `document.visibilityState === "visible"` (and cleanup on unmount).
- Unread badge (`unreadCount > 9 ? "9+" : unreadCount`) shown only when `unreadCount > 0`.
- Accessible dropdown (`role="menu"`, Escape & outside-click dismissal), event tag pill (`COD`, `KHQR Paid`, `New Order`), link to `/orders/${n.order_number}` that calls `markNotificationRead(n.id)`, and "Mark all read" button calling `markAllNotificationsRead()`.

Replace the static `<button aria-label="View notifications">` block in `apps/admin/components/AdminHeader.tsx` with `<NotificationBell />`.

**Step 4: Run tests and typecheck to verify pass**

Run: `pnpm --filter admin test; pnpm --filter admin typecheck`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/admin/lib/api/notificationsApi.ts apps/admin/components/NotificationBell.tsx apps/admin/components/AdminHeader.tsx apps/admin/__tests__/NotificationBell.test.tsx
git commit -m "feat(admin): wire live NotificationBell dropdown to notification-service"
```

---

## Phase 3: Bakong KHQR Payment (`payment-service`, `apps/web`)

### Task 90: `payment-service` Bakong NBC OpenAPI Provider, Expiry Tracking & QR Refresh

**Files:**
- Create: `backend/services/payment-service/apps/payments/providers.py`
- Modify: `backend/services/payment-service/apps/payments/models.py`
- Modify: `backend/services/payment-service/apps/payments/serializers.py`
- Modify: `backend/services/payment-service/apps/payments/khqr.py`
- Modify: `backend/services/payment-service/apps/payments/views.py`
- Modify: `backend/services/payment-service/apps/payments/urls.py`
- Modify: `backend/services/payment-service/config/settings.py`
- Create: `backend/services/payment-service/apps/payments/migrations/0002_payment_khqr_expiry_and_provider_ref.py`
- Test: `backend/services/payment-service/tests/test_payment_service.py`

**Step 1: Write the failing tests**

Append to `backend/services/payment-service/tests/test_payment_service.py`:

```python
@patch("apps.payments.views.OrderServiceClient.notify_order_paid", return_value=True)
@patch("apps.payments.views.OrderServiceClient.get_order_summary")
@patch("apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5")
@patch("apps.payments.providers.BakongOpenAPIProvider.is_configured", return_value=True)
def test_status_poll_auto_settles_when_bakong_reports_paid(
    mock_configured, mock_bakong_check, mock_order_summary, mock_notify, api_client
):
    order_id = "33333333-3333-3333-3333-333333333333"
    mock_order_summary.return_value = {
        "id": order_id,
        "order_number": "CLO-20261205-PAY001",
        "user_id": None,
        "guest_access_token": "guest-tok-123",
        "total_usd": "35.00",
        "total_khr": 143500,
        "payment_status": "UNPAID",
        "status": "PENDING",
    }
    create_res = api_client.post(
        "/api/v1/payments/",
        {"order_id": order_id, "payment_method": "KHQR", "amount_usd": "35.00"},
        format="json",
        HTTP_X_ORDER_TOKEN="guest-tok-123",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    payment_id = create_res.json()["id"]

    mock_bakong_check.return_value = BakongCheckResult(
        paid=True,
        provider_reference="bakong-tx-hash-001",
        raw_response={"responseCode": 0, "data": {"hash": "bakong-tx-hash-001", "amount": 35.0, "currency": "USD"}},
    )

    poll_res = api_client.get(
        f"/api/v1/payments/{payment_id}/status/",
        HTTP_X_ORDER_TOKEN="guest-tok-123",
    )
    assert poll_res.status_code == status.HTTP_200_OK
    assert poll_res.json()["status"] == "COMPLETED"
    assert poll_res.json()["provider_reference"] == "bakong-tx-hash-001"
    mock_notify.assert_called_once()


@patch("apps.payments.views.OrderServiceClient.get_order_summary")
def test_khqr_refresh_rotates_expired_payload_and_extends_expiry(mock_order_summary, api_client):
    order_id = "44444444-4444-4444-4444-444444444444"
    mock_order_summary.return_value = {
        "id": order_id,
        "order_number": "CLO-20261205-PAY002",
        "user_id": None,
        "guest_access_token": "guest-tok-456",
        "total_usd": "20.00",
        "total_khr": 82000,
        "payment_status": "UNPAID",
        "status": "PENDING",
    }
    created = api_client.post(
        "/api/v1/payments/",
        {"order_id": order_id, "payment_method": "KHQR", "amount_usd": "20.00"},
        format="json",
        HTTP_X_ORDER_TOKEN="guest-tok-456",
    ).json()

    Payment.objects.filter(id=created["id"]).update(
        expires_at=timezone.now() - datetime.timedelta(minutes=2)
    )

    expired_res = api_client.get(
        f"/api/v1/payments/{created['id']}/status/",
        HTTP_X_ORDER_TOKEN="guest-tok-456",
    )
    assert expired_res.json()["status"] == "EXPIRED"

    refresh_res = api_client.post(
        f"/api/v1/payments/{created['id']}/refresh/",
        HTTP_X_ORDER_TOKEN="guest-tok-456",
    )
    assert refresh_res.status_code == status.HTTP_200_OK
    assert refresh_res.json()["status"] == "PENDING"
    assert refresh_res.json()["khqr_payload"] != created["khqr_payload"]
```

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/payment-service; python -m pytest -v; Pop-Location`
Expected: FAIL because `providers.py`, `expires_at`, `provider_reference`, and `/refresh/` do not exist.

**Step 3: Write minimal implementation**

Create `backend/services/payment-service/apps/payments/providers.py`:

```python
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import os
import requests
from django.conf import settings


class BakongProviderError(Exception):
    """Raised when NBC Bakong OpenAPI cannot be reached or returns a malformed response."""


@dataclass(frozen=True)
class BakongCheckResult:
    paid: bool
    provider_reference: str = ""
    raw_response: dict | None = None


class BakongOpenAPIProvider:
    @classmethod
    def _base_url(cls) -> str:
        raw = os.environ.get("BAKONG_API_URL") or getattr(
            settings, "BAKONG_API_URL", "https://api-bakong.nbc.gov.kh/v1/"
        )
        return raw.rstrip("/")

    @classmethod
    def _token(cls) -> str:
        return (os.environ.get("BAKONG_API_TOKEN") or getattr(settings, "BAKONG_API_TOKEN", "")).strip()

    @classmethod
    def is_configured(cls) -> bool:
        return bool(cls._token())

    @classmethod
    def check_transaction_by_md5(
        cls,
        md5_hash: str,
        expected_amount: Decimal | None = None,
        expected_currency: str = "USD",
        timeout: int = 8,
    ) -> BakongCheckResult:
        token = cls._token()
        if not token:
            raise BakongProviderError("BAKONG_API_TOKEN is not configured.")

        url = f"{cls._base_url()}/check_transaction_by_md5"
        try:
            resp = requests.post(
                url,
                json={"md5": md5_hash},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=timeout,
            )
        except requests.RequestException as exc:
            raise BakongProviderError(f"Bakong API network error: {exc}") from exc

        if resp.status_code >= 500:
            raise BakongProviderError(f"Bakong API upstream error: HTTP {resp.status_code}")

        try:
            body = resp.json()
        except ValueError as exc:
            raise BakongProviderError("Bakong API returned non-JSON payload.") from exc

        if body.get("responseCode") != 0 or not isinstance(body.get("data"), dict):
            return BakongCheckResult(paid=False, raw_response=body)

        tx_data = body["data"]
        if expected_amount is not None and tx_data.get("amount") is not None:
            try:
                paid_amount = Decimal(str(tx_data["amount"]))
            except (InvalidOperation, ValueError):
                return BakongCheckResult(paid=False, raw_response=body)
            if abs(paid_amount - expected_amount) > Decimal("0.01"):
                return BakongCheckResult(paid=False, raw_response=body)

        tx_currency = str(tx_data.get("currency") or "").upper()
        if tx_currency and tx_currency != expected_currency.upper():
            return BakongCheckResult(paid=False, raw_response=body)

        provider_ref = str(tx_data.get("hash") or tx_data.get("externalRef") or md5_hash)[:150]
        return BakongCheckResult(paid=True, provider_reference=provider_ref, raw_response=body)
```

- Update `Payment` in `models.py`: add `('EXPIRED', 'Expired')` choice, `expires_at`, `last_checked_at`, and `provider_reference`; generate migration `0002_payment_khqr_expiry_and_provider_ref.py`.
- Update `generate_khqr_payload()` in `khqr.py` to accept optional `expiration_minutes: int | None = None` for Tag 99 timestamp calculation.
- Add `KHQR_EXPIRATION_MINUTES` (default `15`) and `BAKONG_POLL_COOLDOWN_SECONDS` (default `3`) in `config/settings.py`.
- Update `PaymentDetailSerializer` to expose `expires_at`, `provider_reference`, and computed `is_expired`.
- Update `views.py` and `urls.py`:
  - `PaymentCreateView`: set `expires_at`, generate KHQR with `expiration_minutes=KHQR_EXPIRATION_MINUTES`, and rotate if an existing `PENDING` payment is expired.
  - `PaymentStatusView` (mapped to `api/v1/payments/<uuid:id>/status/`): handle lazy `EXPIRED` transition and throttled `BakongOpenAPIProvider.check_transaction_by_md5()` auto-settlement.
  - `PaymentRefreshView` (mapped to `api/v1/payments/<uuid:id>/refresh/`): rotate expired/pending KHQR payload, MD5, and `expires_at` after verifying order is still payable.
  - `PaymentVerifyView`: run live Bakong verification when `BakongOpenAPIProvider.is_configured()`, falling back to demo simulation only when unconfigured AND `_demo_verification_enabled()` is True.

**Step 4: Run tests and migration check to verify pass**

Run: `Push-Location backend/services/payment-service; python -m pytest -v; $env:TESTING="True"; python -B manage.py makemigrations --check --dry-run; Pop-Location`
Expected: PASS and `No changes detected`.

**Step 5: Commit**

```bash
git add backend/services/payment-service
git commit -m "feat(payment-service): integrate Bakong OpenAPI MD5 polling, expiry, and KHQR refresh"
```

---

### Task 91: `apps/web` Hardened KHQR Checkout Flow, Server Refresh & Env-Gated Simulator

**Files:**
- Modify: `apps/web/lib/api.ts:214-337`
- Modify: `apps/web/components/KhqrModal.tsx`
- Modify: `apps/web/app/checkout/page.tsx:240-314`
- Test: `apps/web/__tests__/KhqrModal.test.tsx`

**Step 1: Write the failing tests**

Expand `apps/web/__tests__/KhqrModal.test.tsx` to assert:
1. "Simulate Bakong Pay (Test Mode)" is **not rendered** when `NEXT_PUBLIC_ALLOW_DEMO_PAYMENT` is unset/false, and **is rendered** when `"true"`.
2. When `checkPaymentStatus` returns `{ status: "EXPIRED" }` (or countdown reaches 0), clicking "Refresh Payment QR" calls `refreshKhqrPayment(paymentId, orderToken)` and renders the updated QR payload.

```tsx
it("hides the demo payment button unless NEXT_PUBLIC_ALLOW_DEMO_PAYMENT is true", () => {
  delete process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT;
  render(
    <KhqrModal
      isOpen
      onClose={vi.fn()}
      onSuccess={vi.fn()}
      paymentId="pay-1"
      orderNumber="CLO-1"
      khqrPayload="000201010212..."
      amountUsd={25}
      amountKhr={102500}
    />
  );
  expect(screen.queryByRole("button", { name: /simulate bakong pay/i })).toBeNull();
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test -- __tests__/KhqrModal.test.tsx`
Expected: FAIL because the simulate button is currently rendered unconditionally.

**Step 3: Write minimal implementation**

- In `apps/web/lib/api.ts`:
  - Add `expires_at?: string` and `"EXPIRED"` status to `CheckoutApiResponse["payment"]` and `checkPaymentStatus()`.
  - Add `refreshKhqrPayment(paymentId: string, orderToken?: string)` calling `POST /payments/${paymentId}/refresh/`.
  - In `submitOrderCheckout()`, when `paymentMethodUpper === "KHQR"` and `/payments/` fails, throw an explicit `Error("Unable to initialize Bakong KHQR payment. Please retry.")` instead of swallowing the error.
- In `apps/web/components/KhqrModal.tsx`:
  - Accept optional `expiresAt?: string` prop, derive `secondsRemaining` from `expiresAt` (or 300s fallback), and sync local `activeQrPayload` state when backend refresh succeeds.
  - Handle `result.status === "EXPIRED"` inside the polling loop by setting `secondsRemaining(0)`.
  - Wire "Refresh Payment QR" to `refreshKhqrPayment(paymentId, orderToken)` with loading + error feedback.
  - Render the "Simulate Bakong Pay (Test Mode)" button only when `process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT === "true"`.
- In `apps/web/app/checkout/page.tsx`:
  - Pass `expiresAt={khqrData.expiresAt}` to `KhqrModal`.
  - Remove the silent offline fake-order `catch` block (`lines 277-303`); set `serverError` with the backend error message and render an accessible `role="alert"` banner above the submit button so the user keeps their cart and can retry cleanly.

**Step 4: Run tests and typecheck to verify pass**

Run: `pnpm --filter web test; pnpm --filter web typecheck`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/web/lib/api.ts apps/web/components/KhqrModal.tsx apps/web/app/checkout/page.tsx apps/web/__tests__/KhqrModal.test.tsx
git commit -m "feat(web): wire KHQR refresh API, gate demo simulator, and remove offline checkout fallback"
```

---

## Phase 4: Environment Hygiene & Full Cross-Stack Verification

### Task 92: `.env.example` Sync, Full Verification Gates & Live Smoke Checks

**Files:**
- Modify: `apps/web/.env.example`
- Modify: `backend/services/payment-service/.env.example`
- Modify: `infrastructure/docker/docker-compose.yml` (verify `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_ALLOW_DEMO_PAYMENT`, `KHQR_EXPIRATION_MINUTES` passthrough)
- Modify: `docs/plans/task.md` (mark Tasks 83–92 Complete as each finishes)

**Step 1: Update `.env.example` templates**
- Add `NEXT_PUBLIC_SITE_URL=http://localhost:3000` and `NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=false` to `apps/web/.env.example`.
- Add `KHQR_EXPIRATION_MINUTES=15` and `BAKONG_POLL_COOLDOWN_SECONDS=3` to `backend/services/payment-service/.env.example`.

**Step 2: Run full backend verification**

Run:
```powershell
python scripts/run_all_tests.py
ruff check backend packages/py-common
$env:TESTING="True"
python -B backend/services/notification-service/manage.py makemigrations --check --dry-run
python -B backend/services/payment-service/manage.py makemigrations --check --dry-run
python -B backend/services/order-service/manage.py makemigrations --check --dry-run
```
Expected: All pytest suites pass, zero Ruff violations, zero pending migrations.

**Step 3: Run full frontend verification**

Run:
```powershell
pnpm typecheck
pnpm lint
pnpm test
pnpm build
```
Expected: All Turborepo tasks pass cleanly across `web`, `admin`, and workspace packages.

**Step 4: Run live SEO/OG/Notification/KHQR smoke checks**
- Verify `/robots.txt`, `/sitemap.xml`, `/opengraph-image`, and a `/products/<id>` HTML response contain canonical links, `og:title`, `og:image`, `twitter:card`, and `application/ld+json`.
- Verify placing a COD order produces an `ADMIN_IN_APP` + `TELEGRAM` record visible in `apps/admin` Notification Bell and deep-links to `/orders/<order_number>`.
- Verify KHQR modal renders without the simulator button when `NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=false`, expires cleanly, and rotates payload on "Refresh Payment QR".

**Step 5: Commit**

```bash
git add apps/web/.env.example backend/services/payment-service/.env.example infrastructure/docker/docker-compose.yml docs/plans/task.md
git commit -m "chore(config): document SEO, KHQR, and notification env vars and verify suite"
```

---

## Execution Handoff

**Plan complete and saved to `docs/plans/2026-12-05-seo-og-notifications-khqr-plan.md`.**  
**Next step: run `.agent/workflows/execute-plan.md` to execute this plan task-by-task in single-flow mode.**

Execution requirements:
- **Entry workflow:** `.agent/workflows/execute-plan.md`
- **Execution skill:** `.agent/skills/executing-plans/SKILL.md`
- **Enforced execution model:** `.agent/skills/single-flow-task-execution/SKILL.md`
- **Tracking:** update `<project-root>/docs/plans/task.md` (table-only tracker)
