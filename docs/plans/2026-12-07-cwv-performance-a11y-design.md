# Storefront Core Web Vitals & Accessibility 100 Design

**Date:** 2026-12-07
**Branch:** `perf/cwv-a11y-optimization` (from `origin/development` `bdb18c2`)
**Scope:** Production Performance Optimization + Lighthouse Accessibility 100 (Tasks 126–131)

---

## 1. Context & Verified Baseline

After merging PR #35 (`feat/seo-og-remediation`), local Lighthouse testing on `http://localhost:3000/` verified three major wins and surfaced two remaining improvement areas:

| Lighthouse Category / Metric | Prior Score (Tunnel + Dev) | Current Local Score (`localhost:3000`) | Target |
| :--- | :--- | :--- | :--- |
| **SEO** | 69 (`X-Robots-Tag: none` at Cloudflare Quick Tunnel edge) | **100** | 100 |
| **Best Practices** | — | **100** | 100 |
| **CLS** | 0.326 | **0** | 0 |
| **Accessibility** | — | **93** | **100** |
| **Performance** | 80 (Mobile PSI) | **64** (`FCP 1.6s`, `LCP 2.7s`, `SI 3.8s`, `TBT 6,590ms`) | **>= 95** (`next start`) |
| **Agentic Browsing** | — | **2/3** | 3/3 |

### Root-Cause Measurements

1. **Primary `6,590ms` TBT cause (`next dev` vs `next start`):**
   - Probing `http://127.0.0.1:3000/` returned `Cache-Control: no-store` and served **18 scripts totaling `4,332.4 KB`** uncompressed unminified React development bundles (`react-dom-client.development.js` `1,027.4 KB`, `next-devtools` `865.8 KB`, Turbopack/HMR runtime `884.1 KB` + `502.8 KB`).
   - Probing the compiled production server (`next start` on `:3012`) dropped initial payload by **6.5x** to **10 scripts totaling `666.9 KB` uncompressed**.

2. **Remaining Production Performance Bottlenecks (`next start` inspection):**
   - **Root layout JS bloat (`layout-*.js` = `69.6 KB` minified on every route):**
     - `apps/web/components/Header.tsx` (`54.2 KB`) eagerly bundles all desktop Mega-Menus (`men`, `women`, `footwear`), Search Overlay, and Mobile Off-Canvas Drawer into the initial critical path even when closed.
     - `apps/web/components/CartDrawer.tsx` (`11.4 KB`) and `apps/web/components/WishlistDrawer.tsx` (`9.8 KB`) are statically imported in `apps/web/app/layout.tsx` even though both return `null` until opened.
     - `apps/web/context/AuthContext.tsx` imports `getApiBase` from `apps/web/lib/api.ts` (`22.9 KB`) instead of `apps/web/lib/apiClient.ts`, pulling unnecessary API helpers into the root layout chunk.
     - `apps/web/components/Footer.tsx` (366 lines) is marked `"use client"` solely for the newsletter form and scroll-to-top button.
   - **LCP (`2.7s`) & HTML payload bloat (`153.9 KB` on `/`):**
     - `apps/web/components/Header.tsx` sets `priority` on the `36px` navbar logo (`/images/logoDevs.png`), causing Next.js to inject an image preload ahead of the hero garment (`rack-black-denim.webp`).
     - Default 15-entry Next.js `deviceSizes` / `imageSizes` repeat verbose 15-URL `srcSet` strings across 28 images on `/`.

3. **Accessibility (`93` -> `100`) & Agentic (`2/3`) Findings:**
   - **Dark-surface contrast in `Footer.tsx`:** `text-ctrl-red` (`#a35c49` on `#1a1a1a` = `3.47:1`) and `text-paper/40` (`~3.7:1`) / `text-paper/50` fail WCAG AA (`4.5:1`).
   - **Light-surface contrast in `ClothingRack.tsx`:** Inactive tab count `text-ink-soft/70` (`~3.3:1`) fails WCAG AA (`4.5:1`), and `text-terracotta` should use `text-terracotta-dark` (`#8c4e3e` on `#fafaf8` = `~6.0:1`) where used on small 10px labels.
   - **Invalid ARIA pattern in `ClothingRack.tsx`:** Capsule buttons use `role="tablist"` and `role="tab"` without any matching `role="tabpanel"` elements (`aria-controls` / panel relationship absent).
   - **Nested `<footer>` landmark in `ClothingRack.tsx`:** Uses `<footer>` inside a `<section>`, creating a nested footer/contentinfo cue.
   - **Nav landmark labeling in `Header.tsx`:** Primary `<nav>` lacks `aria-label="Primary navigation"`, and `robots.ts` emits a legacy non-RFC-9309 `Host:` directive.

---

## 2. Approaches Evaluated

| Option | Summary | Trade-offs | Decision |
| :--- | :--- | :--- | :--- |
| **A. Surgical Code-Splitting + RSC Footer + Full A11y Fix** | Decouple `AuthContext` from `lib/api.ts`; convert `Footer` to RSC with small client islands (`FooterNewsletter`, `ScrollToTopButton`); lazy-load closed overlays (`StorefrontOverlays`, `HeaderMegaMenu`, `HeaderSearchOverlay`, `HeaderMobileDrawer`) via `next/dynamic(..., { ssr: false })`; fix LCP preload order & `next.config.ts` image widths; fix all WCAG AA contrast and ARIA issues. | Preserves 100% SSR crawlable links, keeps zero CLS, slashes `layout-*.js` by ~55–65%, low regression risk. | **Selected** |
| **B. Minimal Quick Patch** | Fix `AuthContext` import, remove logo `priority`, tighten `deviceSizes`, and patch A11y only. | Leaves ~50 KB of closed drawers, mega-menus, and static footer markup inside root client JS. | Rejected |
| **C. Deep Storefront Rewrite** | Remove client React state from homepage rack and rewrite interactions with CSS/Server Actions. | Breaks interactive ScrollSpy + spring hover physics; excessive rewrite cost (YAGNI). | Rejected |

---

## 3. Architecture & Component Design (Approach A)

### 3.1 Root Layout Client JS & Hydration Reduction
- `apps/web/context/AuthContext.tsx`: import `getApiBase` directly from `@/lib/apiClient` instead of `@/lib/api`.
- `apps/web/components/StorefrontOverlays.tsx` (`"use client"`): owns dynamic imports (`next/dynamic(..., { ssr: false })`) for `CartDrawer`, `WishlistDrawer`, and `Toast`. Only mounts each portal when `isDrawerOpen` or `toastMessage` is truthy so cold initial load pays `0 B` for closed overlays.
- `apps/web/components/Footer.tsx`: remove `"use client"`, keep all 4 navigation columns, flagship details, and Bakong/COD badges as static Server Component HTML. Extract interactive pieces into:
  - `apps/web/components/FooterNewsletter.tsx` (`"use client"`, state for capsule email subscription)
  - `apps/web/components/ScrollToTopButton.tsx` (`"use client"`, smooth-scroll trigger button)
- `apps/web/components/Header.tsx`: keep sticky shell, skip-link-friendly top bar, crawlable `<Link href="...">` primary `<nav aria-label="Primary navigation">`, and utility icon buttons inline so SSR HTML & SEO remain 100% intact. Extract closed overlays into `apps/web/components/header/`:
  - `HeaderSearchOverlay.tsx` (loaded via `next/dynamic(..., { ssr: false })` when `isSearchOpen` is `true`, plus `Search` key handler remains lightweight in `Header.tsx`)
  - `HeaderMegaMenu.tsx` (loaded via `next/dynamic(..., { ssr: false })` when `activeMenu !== null`)
  - `HeaderMobileDrawer.tsx` (loaded via `next/dynamic(..., { ssr: false })` when `isMobileMenuOpen` is `true`)
  - `apps/web/lib/catalog-links.ts`: shared pure `buildCatalogHref` helper reused across `Header` and its lazy subcomponents.

### 3.2 LCP Priority, HTML Weight & Crawler Hygiene
- `apps/web/components/Header.tsx`: remove `priority` from navbar `<Image src="/images/logoDevs.png" ... />` (`loading="eager"` is sufficient; no speculative preload competing with LCP).
- `apps/web/components/ClothingRack.tsx`: pass `priority={currentIdx === 0}` and `fetchPriority={currentIdx === 0 ? "high" : undefined}` on index `0` garment so only the single true LCP image preloads with high fetch priority.
- `apps/web/next.config.ts`: configure compact `images.deviceSizes: [640, 828, 1080, 1280, 1920]` and `images.imageSizes: [32, 48, 96, 180, 280, 384]` to prevent 15-entry `srcSet` bloat per `<img>` across `/` HTML.
- `apps/web/app/robots.ts`: remove legacy non-RFC-9309 `host: siteUrl` field while preserving `allow`, `disallow`, and `sitemap`.

### 3.3 Accessibility 100 (WCAG AA Contrast + ARIA Semantics)
- `apps/web/app/globals.css`: add `--accent-terracotta-on-dark: #e59985` (`@theme inline` color `terracotta-light`), achieving **~7.6:1** contrast on `--charcoal` (`#1a1a1a`).
- `apps/web/components/Footer.tsx` & `FooterNewsletter.tsx`: upgrade `text-ctrl-red` on `#1a1a1a` to `text-terracotta-light`, replace `text-paper/40` / `text-paper/50` / `text-paper/60` with `text-paper/75` or higher (`>= 6.5:1` on `#1a1a1a`), and replace `placeholder:text-paper/40` with `placeholder:text-paper/65`.
- `apps/web/components/ClothingRack.tsx`:
  - Replace `role="tablist"` / `role="tab"` / `aria-selected` on the capsule filter pill group with `role="group" aria-label="Collection capsules"` and `<button type="button" aria-pressed={isActive}>`, eliminating orphan `tab` roles without `tabpanel`s.
  - Replace `text-ink-soft/70` (`~3.3:1`) with `text-ink-soft` (`~6.9:1`), and use `text-terracotta-dark` (`#8c4e3e`, `~6.0:1`) for small uppercase capsule badges on light backgrounds.
  - Replace nested `<footer>` inside `<section>` with `<div className="...">`.

---

## 4. Verification & Success Criteria

1. Unit test coverage (TDD) for:
   - `StorefrontOverlays` lazy conditional mounting
   - `Footer` dark-surface contrast & `FooterNewsletter` interactive submission
   - `Header` primary nav landmark (`aria-label="Primary navigation"`), no navbar logo preload priority, lazy overlay activation
   - `ClothingRack` valid `role="group"` + `aria-pressed` semantics and no nested `<footer>`
   - `robots.ts` RFC 9309 cleanliness & `next.config.ts` bounded image widths
2. Full workspace quality gate: `pnpm --filter web test`, `pnpm --filter admin test`, `pnpm typecheck`, `pnpm lint`, `pnpm exec turbo run build --concurrency=1`.
3. Production runtime verification via isolated `next start`: measure reduced `layout-*.js` and `/` HTML KB, verify single hero image `<link rel="preload">`, and guide user to run Incognito Lighthouse against `pnpm --filter web start` (not `next dev`).
