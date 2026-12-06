# SEO & Open Graph Audit, Remediation Plan & Testing Guide

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Date:** 2026-12-06  
**Base Branch:** `development` (`b7b960f`)  
**Branch:** `docs/seo-og-remediation-plan`  
**Goal:** Close every critical SEO, crawlability, structured data, and Open Graph defect across `apps/web`, `apps/admin`, and `product-service` so all products index cleanly under canonical slug URLs with verified 1200x630 PNG social previews.  
**Architecture:** Harden the existing Next.js 16 App Router metadata/JSON-LD pipeline, Django DRF `product-service` catalog serializer/pagination, and Docker/Kubernetes runtime domain wiring without introducing new infrastructure. All changes follow TDD and single-flow execution.  
**Tech Stack:** Next.js 16.4, React 19.3, TypeScript 5, Tailwind CSS v4, Django 6.1+, Django REST Framework 3.15+, Vitest 5, Pytest, Docker, Kubernetes (Kustomize).

---

## 1. Baseline & SEO Health Index (`67 / 100 — Fair`)

### Baseline Scope & Assumptions
- **Business Context:** B2C e-commerce apparel storefront (`Clothes™`, Phnom Penh / Cambodia, USD pricing, Bakong KHQR + COD) running Next.js 16 App Router (`apps/web`), internal Admin Console (`apps/admin`), and Django DRF microservices (`product-service`).
- **Already Implemented (PR #30):** Centralized SEO/JSON-LD builders in `apps/web/lib/seo.ts`, XSS-safe `apps/web/components/JsonLd.tsx`, root `metadataBase`/`openGraph`/`twitter` in `apps/web/app/layout.tsx`, generated brand OG PNG at `apps/web/app/opengraph-image.tsx`, dynamic `apps/web/app/robots.ts` and `apps/web/app/sitemap.ts`, product `generateMetadata` + `Product`/`BreadcrumbList` JSON-LD in `apps/web/app/products/[id]/page.tsx`, and `noindex` guards on private routes & `apps/admin/app/layout.tsx`.
- **Explicit Limitations:** Source-code audit only (no live Google Search Console, crawl log, or external backlink data). Score reflects **SEO readiness**, not guaranteed rankings.

### Category Breakdown

| Category | Score | Weight | Weighted Contribution |
| :--- | :---: | :---: | :---: |
| Crawlability & Indexation | 40 | 30% | 12.0 |
| Technical Foundations | 70 | 25% | 17.5 |
| On-Page Optimization & Open Graph | 77 | 20% | 15.4 |
| Content Quality & E-E-A-T | 87.5 | 15% | 13.1 |
| Authority & Trust Signals | 90 | 10% | 9.0 |
| **Overall SEO Health Index** | **67 / 100** | **100%** | **67.0** |

> [!WARNING]
> **Critical Blockers Present:** Two Critical indexation defects (paginated sitemap truncation dropping products #25+ and internal links pointing to non-canonical `/products/<id>` URLs) currently prevent full catalog indexation and canonical consolidation.

---

## 2. Missing & Broken SEO Implementation Gaps

1. **[CRITICAL] `sitemap.xml` & `/catalog` silently drop products past #24** *(Crawlability & Indexation · -15)*
   - **Evidence:** `backend/services/product-service/config/settings.py:134-135` sets DRF `PAGE_SIZE: 24`, `backend/services/product-service/apps/catalog/management/commands/seed_data.json` contains **26 products**, yet `fetchCatalogProducts()` in `apps/web/lib/api.ts:99-131` only fetches page 1 and ignores `data.next`.
   - **Why It Matters:** Products #25+ are completely absent from `apps/web/app/sitemap.ts:16-22` and the rendered catalog.

2. **[CRITICAL] Every internal product link conflicts with Canonical & Sitemap URLs (and no 308 redirect)** *(Crawlability & Indexation · -15)*
   - **Evidence:** `apps/web/app/sitemap.ts:18`, `apps/web/lib/seo.ts:62`, and `apps/web/app/products/[id]/page.tsx:36` declare canonical URLs as `/products/<slug>`, **but** all internal storefront links point to numeric `/products/<id>`: `apps/web/app/page.tsx:276`, `apps/web/components/ClothingRack.tsx:205,347`, `apps/web/components/PiecesList.tsx:59`, `apps/web/components/ProductCard.tsx:52,69`, `apps/web/components/CartItemRow.tsx:57`, `apps/web/app/wishlist/WishlistClient.tsx:414,465`, and `apps/web/components/WishlistDrawer.tsx:163,179`. Visiting `/products/7` returns `200 OK` instead of redirecting to `/products/washed-linen-shirt`.
   - **Why It Matters:** Splits link equity across duplicate URLs and triggers Google Search Console *"Duplicate, Google chose different canonical than user"*.

3. **[HIGH] Root `layout.tsx` leaks `canonical: "/"` onto child pages + `/wishlist` is indexable thin content** *(Crawlability & Indexation · -10)*
   - **Evidence:** `apps/web/app/layout.tsx:35-37` sets `alternates: { canonical: "/" }` globally. Any route without its own `alternates.canonical`—including `apps/web/app/wishlist/page.tsx:4-8` (which has no `NO_INDEX_METADATA` and renders only a loading spinner during SSR in `apps/web/app/wishlist/WishlistClient.tsx:104-112`)—inherits canonical `"/"`.
   - **Why It Matters:** Signals duplicate homepages to Google and indexes an empty `localStorage` spinner page.

4. **[HIGH] Main header navigation uses `<button>` instead of crawlable `<Link>` + broken links** *(Crawlability & Indexation · -10)*
   - **Evidence:**
     - `apps/web/components/Header.tsx:317-393,557-800`: Men, Women, Footwear, Archive, and all mega-menu links are `<button onClick={() => navigateFilter(...)}>`—search engine crawlers do not follow `<button>` elements.
     - `apps/web/components/Footer.tsx:148`: links to `/catalog?dept=footwear` (invalid; app expects `dept=shoes`).
     - `apps/web/components/Footer.tsx:140`: links to `/catalog?audience=unisex` (ignored by `apps/web/components/CatalogClient.tsx:28`).
     - `apps/web/components/Footer.tsx:164`: `#pieces` breaks on non-home pages (should be `/#pieces`).
     - `apps/web/components/ClothingRack.tsx:422`: `<a href="#catalog">` is a dead anchor on `/` (no `id="catalog"` exists on Home).
     - `apps/web/app/page.tsx:492`: bare `href="https://t.me/"` placeholder (Footer uses `https://t.me/clothesconcierge`).
     - `apps/web/app/not-found.tsx:31-36`: says `"Return to Catalog"` but links to `"/"`.

5. **[HIGH] Uncached `force-dynamic` + `cache: "no-store"` on every SEO landing page** *(Technical Foundations · -10)*
   - **Evidence:** `apps/web/app/page.tsx:9`, `apps/web/app/catalog/page.tsx:7`, `apps/web/app/products/[id]/page.tsx:17`, and `apps/web/lib/api.ts:117`.
   - **Why It Matters:** Forces uncached Django round-trips on every hit, hurting TTFB and LCP instead of using ISR (`revalidate = 60`).

6. **[HIGH] Incomplete / mismatched Structured Data (JSON-LD)** *(Technical Foundations · -10)*
   - **Evidence:**
     - `buildProductJsonLd()` (`apps/web/lib/seo.ts:60-88`) omits `images[]` gallery (`transformDjangoProduct` in `apps/web/lib/api.ts:57-93` drops `item.images`), `category`, `material` (`product.fabric`), `itemCondition`, `offers.shippingDetails`, `offers.hasMerchantReturnPolicy`, and multi-variant `Offer`/`AggregateOffer` pricing/stock (causes Google Rich Results Test Merchant Listing warnings).
     - Visual breadcrumbs on `apps/web/app/products/[id]/page.tsx:100-139` show up to 6 unlinked `<span>` levels while `BreadcrumbList` JSON-LD (`lines 89-93`) only emits 3 levels.
     - `apps/web/app/catalog/page.tsx:78-84` renders a visible breadcrumb and product list, yet emits **zero** `BreadcrumbList` or `CollectionPage`/`ItemList` JSON-LD.
     - `buildOrganizationJsonLd()` (`apps/web/lib/seo.ts:34-43`) omits `sameAs`, `contactPoint`, and BKK1 Phnom Penh `address` / `ClothingStore` details shown in `apps/web/components/Footer.tsx:217-261`.

7. **[HIGH] Missing E-E-A-T trust pages & hardcoded category counts** *(Content Quality & E-E-A-T · -10)*
   - **Evidence:** No `/about`, `/shipping-returns`, `/privacy`, or `/terms` routes exist in `apps/web/app/` despite referencing a BKK1 flagship studio and 30-day size exchanges in `apps/web/components/Footer.tsx:248-266`. Also `apps/web/app/page.tsx:168-242` hardcodes `"14 Styles / 12 Styles / 8 Styles / 9 Pieces"` instead of real DB counts.

8. **[MEDIUM] Runtime `SITE_URL` build-time bake-in, fake sitemap `lastmod`, `robots.txt` vs `noindex` conflict, & Admin crawl hardening** *(Crawlability · -10)*
   - **Evidence:**
     - `apps/web/lib/seo.ts:17` reads only `NEXT_PUBLIC_SITE_URL` (inlined at `docker build` time as `http://localhost:3000` per `apps/web/Dockerfile:19`); `apps/web/app/robots.ts` lacks `force-dynamic`; `infrastructure/kubernetes/base/deployments/web.yaml:31-38` never injects `SITE_URL`.
     - `apps/web/app/sitemap.ts:9` sets `lastModified: new Date()` on every request because `ProductListSerializer` (`backend/services/product-service/apps/catalog/serializers.py:40-52`) omits `updated_at`.
     - `apps/web/app/robots.ts:11-21` disallows `/invoice` and `/tracking`, preventing Googlebot from reading their `<meta name="robots" content="noindex">` tags if externally linked; meanwhile `apps/admin` has no `app/robots.ts` and `apps/admin/next.config.ts` sets no `X-Robots-Tag: noindex, nofollow` header.

9. **[MEDIUM] Filtered `/catalog` SSR mismatch, Title/Heading issues, Manifest, & Verification hooks** *(Technical / On-Page / Authority · -23)*
   - `apps/web/app/catalog/page.tsx:71-103` ignores `searchParams` during SSR (renders all products and `<h1>Complete Collection</h1>` even for `/catalog?audience=men`).
   - `apps/web/app/wishlist/page.tsx:5` title + root template renders duplicate brand: `Saved Wishlist & Lookbook — Clothes™ Cambodia | Clothes™` (67 chars); root default title (`apps/web/app/layout.tsx:31`) is 66 chars (truncates in SERPs).
   - Heading skips: `apps/web/app/page.tsx:296` uses `<h4>` directly under `<h2>`; `apps/web/components/Footer.tsx:44` puts an `<h2>` inside the global `<footer>` on every page.
   - Missing `apps/web/app/manifest.ts`, `viewport`/`themeColor`, `verification.google` meta hook in `layout.tsx`, `images.formats: ["image/avif", "image/webp"]` in `apps/web/next.config.ts`, and duplicate `favicon.ico` in both `apps/web/app/` and `apps/web/public/`.

---

## 3. Missing & Broken Open Graph & Twitter Card Gaps

1. **[HIGH] Product pages lack a `1200x630` PNG OG card — raw portrait `.webp` thumbnails break/crop social previews**
   - **Evidence:** `apps/web/app/products/[id]/page.tsx:42-68` uses raw `product.thumbnail` (`.webp`, portrait ~`722x1003` cutouts in `apps/web/public/collection/`) with **no `width`, `height`, or `type`**.
   - **Why It Matters:** Facebook, X (`summary_large_image`), LinkedIn, and Telegram crop portrait cutouts awkwardly to `1.91:1`, and **WhatsApp / older OG scrapers frequently fail to render `.webp` `og:image`**. Adding `apps/web/app/products/[id]/opengraph-image.tsx` (generating a `1200x630` PNG card with product photo, title, USD price, and Clothes™ branding) fixes every social platform at once.

2. **[HIGH] Filtered `/catalog` shares get overwritten by `openGraph.url: "/catalog"`**
   - **Evidence:** `apps/web/app/catalog/page.tsx:47-52` sets `openGraph.url: "/catalog"` even when `?audience=men` or `?dept=shoes` is present.
   - **Why It Matters:** When a user shares `/catalog?audience=men` on Facebook or Telegram, the scraper follows `og:url` to `/catalog` and replaces the `"Men's"` preview with generic `"All Products"`.

3. **[HIGH] Root `layout.tsx` `openGraph.url: "/"` leaks & overrides `app/opengraph-image.tsx` metadata**
   - **Evidence:** `apps/web/app/layout.tsx:38-59` sets `openGraph.url: "/"` globally and manually specifies `images: [{ url: "/opengraph-image", ... }]` instead of letting Next.js auto-wire `apps/web/app/opengraph-image.tsx` (which drops `og:image:type="image/png"` and cache-busting query hashes).

4. **[MEDIUM] Shallow-merge drops `og:locale`, missing `twitter:image:alt` & `product:*` OG tags**
   - **Evidence:**
     - Overriding `openGraph` in `apps/web/app/catalog/page.tsx:47` and `apps/web/app/products/[id]/page.tsx:50` drops `locale: "en_US"` inherited from root `layout.tsx`.
     - `metadata.other` in `apps/web/app/products/[id]/page.tsx:69-72` outputs `<meta name="product:price:amount">` instead of RDFa `property="product:price:amount"` and omits `product:availability` (`instock` / `oos`) and `product:brand`.
     - `twitter.images` uses bare strings instead of `{ url, alt }` objects (missing `twitter:image:alt`), and `twitter:site` is unset.

---

## 4. Actionable TDD Implementation Plan (Tasks 113–121)

### Task 113: Fix Product API Pagination (`data.next`), Expose `updated_at` & `images[]`, and Enable ISR
- **Files:**
  - Modify: `backend/services/product-service/apps/catalog/serializers.py:32-80`
  - Modify: `packages/types/src/index.ts:31-51`
  - Modify: `apps/web/lib/api.ts:57-154`
  - Modify: `apps/web/app/page.tsx:9`, `apps/web/app/catalog/page.tsx:7`, `apps/web/app/products/[id]/page.tsx:17`
  - Test: `backend/services/product-service/tests/test_product_service.py`, `apps/web/__tests__/crawl-routes.test.ts`
- **Implementation:** Add `updated_at` to `ProductListSerializer` & `ProductDetailSerializer`; map `updatedAt` & `images` in `transformDjangoProduct()`; update `fetchCatalogProducts()` to follow DRF `data.next` pagination until exhausted (guarded by max-page cap) with `next: { revalidate: 60 }` for unfiltered catalog reads; switch Home/Catalog/Product pages from `force-dynamic` to `revalidate = 60` and emit real `product.updatedAt` in `apps/web/app/sitemap.ts`.
- **Verify:** Run `Push-Location backend/services/product-service; python -m pytest -v; Pop-Location` and `pnpm --filter web test -- __tests__/crawl-routes.test.ts` → Expected: PASS, all 26+ products returned with real `lastModified`.

### Task 114: Unify All Internal Product Links to `/products/<slug>` and Add `308` Permanent Redirect
- **Files:**
  - Modify: `apps/web/app/page.tsx:276`, `apps/web/components/ClothingRack.tsx:205,347`, `apps/web/components/PiecesList.tsx:59`, `apps/web/components/ProductCard.tsx:52,69`, `apps/web/components/CartItemRow.tsx:57`, `apps/web/app/wishlist/WishlistClient.tsx:414,465`, `apps/web/components/WishlistDrawer.tsx:163,179`
  - Modify: `apps/web/app/products/[id]/page.tsx:76-87`
  - Modify: `packages/types/src/index.ts:53-81` (optional `productSlug` on cart/wishlist items)
  - Test: `apps/web/__tests__/product-metadata.test.ts`
- **Implementation:** Update every storefront `<Link>` and `router.push()` to target `/products/${product.slug || product.id}`; in `ProductPage`, if `id` is numeric (`^\d+$`) and `product.slug` exists and differs, invoke `permanentRedirect(`/products/${product.slug}`)`.
- **Verify:** `curl.exe -I http://localhost:3000/products/1` → Expected: `HTTP/1.1 308 Permanent Redirect` with `Location: /products/raw-denim-jacket`.

### Task 115: Runtime `SITE_URL`, Fix Root `canonical`/`og:url` Leak, Manifest/Viewport/Verification, & `noindex` `/wishlist`
- **Files:**
  - Modify: `apps/web/lib/seo.ts:16-19`
  - Modify: `apps/web/app/layout.tsx:28-67`
  - Modify: `apps/web/app/page.tsx` (add `export const metadata: Metadata`)
  - Modify: `apps/web/app/wishlist/page.tsx:1-12`
  - Create: `apps/web/app/manifest.ts`
  - Delete: `apps/web/public/favicon.ico` (keep `apps/web/app/favicon.ico`)
  - Test: `apps/web/__tests__/seo.test.ts`, `apps/web/__tests__/root-metadata.test.ts`
- **Implementation:** Resolve `process.env.SITE_URL?.trim() || process.env.NEXT_PUBLIC_SITE_URL?.trim() || "http://localhost:3000"` in `getSiteUrl()`; move `alternates.canonical: "/"` and `openGraph.url: "/"` from `layout.tsx` to `page.tsx`; shorten default title under 60 chars; export `viewport` + `themeColor` and `verification: { google: process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION }` when set; mark `wishlist/page.tsx` with `NO_INDEX_METADATA` and title `"Saved Wishlist"` (avoiding duplicated `| Clothes™`).
- **Verify:** `pnpm --filter web test -- __tests__/seo.test.ts __tests__/root-metadata.test.ts` → Expected: PASS, `/wishlist` emits `robots: { index: false, follow: false }` and inherits no `canonical: "/"`.

### Task 116: Build Dynamic `1200x630` PNG Product OG Card & Fix OG/Twitter Metadata
- **Files:**
  - Create: `apps/web/app/products/[id]/opengraph-image.tsx`
  - Modify: `apps/web/app/layout.tsx:38-59`
  - Modify: `apps/web/app/products/[id]/page.tsx:21-74`
  - Modify: `apps/web/app/catalog/page.tsx:22-69`
  - Test: `apps/web/__tests__/product-metadata.test.ts`
- **Implementation:** Create `apps/web/app/products/[id]/opengraph-image.tsx` rendering a `1200x630` PNG card (`contentType = "image/png"`) displaying the product image, title, formatted USD price, category, and `Clothes™` branding; let Next.js auto-wire `app/opengraph-image.tsx` on root/home; set explicit `width: 1200, height: 630, type: "image/png"`, `locale: "en_US"`, `{ url, alt }` in `twitter.images`, `product:availability` & `product:brand`, and preserve query parameters on `catalog/page.tsx` `openGraph.url` when filtered.
- **Verify:** `curl.exe -I http://localhost:3000/products/raw-denim-jacket/opengraph-image` → Expected: `200 OK`, `content-type: image/png`.

### Task 117: Harden `robots.ts`, `X-Robots-Tag` Headers, Admin `robots.ts`, & K8s `SITE_URL`
- **Files:**
  - Modify: `apps/web/app/robots.ts`
  - Modify: `apps/web/next.config.ts`
  - Create: `apps/admin/app/robots.ts`
  - Modify: `apps/admin/next.config.ts`
  - Modify: `infrastructure/kubernetes/base/deployments/web.yaml:31-38`
  - Test: `apps/web/__tests__/crawl-routes.test.ts`, `apps/admin/__tests__/admin-metadata.test.ts`
- **Implementation:** Add `export const dynamic = "force-dynamic"` to `apps/web/app/robots.ts`; disallow `/wishlist` and remove `/invoice` & `/tracking` from `Disallow` (letting `X-Robots-Tag: noindex, nofollow` + `<meta name="robots" content="noindex">` handle de-indexing cleanly); configure `headers()` in `apps/web/next.config.ts` for private routes and `apps/admin/next.config.ts` for `/(.*)`; create `apps/admin/app/robots.ts` blocking `/`; add `SITE_URL` env wiring to K8s `web.yaml`.
- **Verify:** `curl.exe -I http://localhost:3001/` and `curl.exe -s http://localhost:3001/robots.txt` → Expected: `X-Robots-Tag: noindex, nofollow` and `Disallow: /`.

### Task 118: Upgrade JSON-LD Structured Data for Google Rich Results
- **Files:**
  - Modify: `apps/web/lib/seo.ts:34-101`
  - Modify: `apps/web/app/products/[id]/page.tsx:88-139`
  - Modify: `apps/web/app/catalog/page.tsx:71-105`
  - Test: `apps/web/__tests__/seo.test.ts`, `apps/web/__tests__/product-metadata.test.ts`
- **Implementation:** Enrich `buildProductJsonLd()` with `images[]` gallery, `category`, `material`, `itemCondition` (`NewCondition`), `shippingDetails` (Cambodia delivery), `hasMerchantReturnPolicy` (30-day exchange), and variant `AggregateOffer`/`Offer` mapping; enrich `buildOrganizationJsonLd()` with `ClothingStore`, BKK1 Phnom Penh `address`, `contactPoint`, and `sameAs` (`https://t.me/clothesconcierge`); align product visual `<Link>` breadcrumbs with `buildBreadcrumbJsonLd()`; add `BreadcrumbList` + `CollectionPage`/`ItemList` JSON-LD to `apps/web/app/catalog/page.tsx`.
- **Verify:** `pnpm --filter web test -- __tests__/seo.test.ts` passes and rendered product HTML passes Google Rich Results Test (`0 errors`).

### Task 119: Fix Crawlable Navigation, SSR Catalog Filters, Heading Hierarchy, & Dead Links
- **Files:**
  - Modify: `apps/web/components/Header.tsx:317-393,557-800`
  - Modify: `apps/web/components/Footer.tsx:44,140,148,164`
  - Modify: `apps/web/components/CatalogClient.tsx:28`
  - Modify: `apps/web/components/ClothingRack.tsx:422`
  - Modify: `apps/web/app/page.tsx:168-242,296,492`
  - Modify: `apps/web/app/catalog/page.tsx:71-105`
  - Modify: `apps/web/app/not-found.tsx:31-36`
- **Implementation:** Convert category `<button>` triggers in `Header.tsx` to `<Link href="/catalog?...">`; fix Footer (`dept=shoes`, `/#pieces`, `unisex` support in `CatalogClient.tsx`), Home (`https://t.me/clothesconcierge`, real counts per category, `<h3>` under `<h2>`), `ClothingRack.tsx` (`/catalog` link), `not-found.tsx` (`/catalog` href), and `Footer.tsx` (`<p>` instead of global `<h2>`); read `searchParams` (`audience`, `dept`, `subcategory`, `q`, `sort`) in SSR `catalog/page.tsx` so raw HTML renders the matching `<h1>` and filtered items.
- **Verify:** `curl.exe -s "http://localhost:3000/catalog?audience=men"` → Expected: SSR HTML contains `Men's` `<h1>` and filtered product links.

### Task 120: Add E-E-A-T Trust & Policy Pages and Tune Image Formats
- **Files:**
  - Create: `apps/web/app/about/page.tsx`
  - Create: `apps/web/app/shipping-returns/page.tsx`
  - Create: `apps/web/app/privacy/page.tsx`
  - Create: `apps/web/app/terms/page.tsx`
  - Modify: `apps/web/components/Footer.tsx`, `apps/web/app/sitemap.ts`, `apps/web/next.config.ts`
- **Implementation:** Create concise, authentic trust/policy pages reflecting BKK1 flagship studio, Phnom Penh Express / 24-province shipping, Bakong KHQR/COD terms, and 30-day doorstep size exchanges; link them in `Footer.tsx`; add them to `sitemap.ts`; configure `images: { formats: ["image/avif", "image/webp"] }` in `apps/web/next.config.ts`.
- **Verify:** `pnpm --filter web build` succeeds and all 4 routes return `200` and appear in `/sitemap.xml`.

### Task 121: End-to-End SEO & Open Graph Verification
- **Files:**
  - Test: `apps/web/__tests__/*.test.ts`, `apps/admin/__tests__/*.test.ts`
- **Implementation:** Run full frontend/backend automated test suites, `pnpm typecheck`, `pnpm lint`, `pnpm build`, live SSR curl verification, and external validator checks documented in Section 5.
- **Verify:** `pnpm --filter web test; pnpm --filter admin test; pnpm typecheck; pnpm lint; pnpm build` → Expected: All checks pass with exit code 0.

---

## 5. Where & How to Test SEO & Open Graph When Done

### Stage 1 — Local Automated & Raw SSR Verification (Before Tunneling/Deploying)
Build and start production `apps/web` (`pnpm --filter web build; pnpm --filter web start`) alongside the backend services and inspect the **raw server-rendered HTML**:

```powershell
# 1. Automated SEO & metadata unit tests
pnpm --filter web test -- __tests__/seo.test.ts __tests__/root-metadata.test.ts __tests__/product-metadata.test.ts __tests__/crawl-routes.test.ts
pnpm --filter admin test -- __tests__/admin-metadata.test.ts

# 2. Verify robots.txt, sitemap.xml, and OG PNG image headers
curl.exe -s http://localhost:3000/robots.txt
curl.exe -s http://localhost:3000/sitemap.xml | Select-String "<loc>"
curl.exe -I http://localhost:3000/opengraph-image
curl.exe -I http://localhost:3000/products/raw-denim-jacket/opengraph-image

# 3. Verify 308 redirect from numeric ID -> canonical slug
curl.exe -I http://localhost:3000/products/1

# 4. Inspect raw SSR meta, OG, Twitter, canonical, and JSON-LD tags
(Invoke-WebRequest -Uri "http://localhost:3000/products/raw-denim-jacket" -UseBasicParsing).Content |
  Select-String -Pattern '<title>|canonical|og:|twitter:|product:|application/ld\+json|robots'

# 5. Verify admin is completely blocked (robots.txt + X-Robots-Tag)
curl.exe -I http://localhost:3001/
curl.exe -s http://localhost:3001/robots.txt
```

### Stage 2 — Test Localhost with Real External Scrapers (Temporary HTTPS Tunnel)
Social & Google crawlers cannot reach `localhost:3000`. Before deploying:
1. Open a temporary HTTPS tunnel:
   ```powershell
   cloudflared tunnel --url http://localhost:3000
   # or: ngrok http 3000
   ```
2. Set `SITE_URL=https://<your-tunnel-domain>` (and `NEXT_PUBLIC_SITE_URL`) and restart `apps/web` so `og:image`, `og:url`, `canonical`, and JSON-LD emit the public tunnel HTTPS URL.
3. Validate `/`, `/catalog?audience=men`, and `/products/raw-denim-jacket` against the online tools below.

### Stage 3 — Official Online Validators Checklist

#### Open Graph & Social Card Validators
| Platform / Tool | URL / How to Access | What to Verify |
| :--- | :--- | :--- |
| **Telegram `@WebpageBot`** *(Top priority for Cambodia)* | Open Telegram → message `@WebpageBot` → send URL | Exact Telegram link preview & forces Telegram cache refresh |
| **Meta / Facebook Sharing Debugger** | https://developers.facebook.com/tools/debug/ | Click **Scrape Again**; verify `og:title`, `og:description`, `1200x630` PNG image, and `og:url` on filtered catalog URLs |
| **OpenGraph.xyz** | https://www.opengraph.xyz/ | Side-by-side Facebook, X, LinkedIn, Discord, and Slack previews |
| **LinkedIn Post Inspector** | https://www.linkedin.com/post-inspector/ | `og:image` aspect ratio, title length, HTTPS image fetchability |
| **WhatsApp Live Share** | Send URL to yourself in WhatsApp | PNG `< 300KB` thumbnail loads reliably |
| **X (Twitter) Composer** | Paste URL into a draft post on https://x.com | `summary_large_image` renders full-width without clipping |

#### Technical SEO, Schema & Performance Validators
| Tool | URL | What to Verify |
| :--- | :--- | :--- |
| **Google Rich Results Test** | https://search.google.com/test/rich-results | Test via URL or **Code** tab (raw SSR HTML); **Product snippets**, **Merchant listings**, and **Breadcrumbs** pass with 0 errors |
| **Schema.org Validator** | https://validator.schema.org/ | Validates `Organization`/`ClothingStore`, `WebSite`, `CollectionPage`/`ItemList`, `Product`, and `BreadcrumbList` |
| **Chrome DevTools → Lighthouse** | `F12` → **Lighthouse** (Mobile & Desktop) | Target **SEO >= 95**, crawlable links, valid `robots.txt`, canonical, `meta description`, CWV (`LCP < 2.5s`, `INP < 200ms`, `CLS < 0.1`) |
| **PageSpeed Insights** *(Post-deploy)* | https://pagespeed.web.dev/ | Real-world field + lab Core Web Vitals & mobile SEO |
| **Screaming Frog SEO Spider** | https://www.screamingfrog.co.uk/seo-spider/ | Crawl local/staging (`<= 500` URLs free): 0 broken links, 0 canonical mismatches, H1/H2 hierarchy, `noindex`/`X-Robots-Tag` |
| **Google Search Console** *(Post-deploy)* | https://search.google.com/search-console | Verify domain, submit `/sitemap.xml`, run **URL Inspection → Test Live URL**, confirm private routes excluded, monitor **Merchant Listings** |
