# Storefront Core Web Vitals & Accessibility 100 Implementation Plan

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Goal:** Cut root layout client JS, improve production LCP and TBT, trim `srcSet` HTML weight, and raise Lighthouse Accessibility from `93` to `100` on `apps/web` while keeping SEO `100`, Best Practices `100`, and CLS `0`.

**Architecture:** Apply surgical code-splitting across global shell components without sacrificing SSR SEO links: decouple `AuthContext` from `lib/api.ts`, lazy-load closed overlays (`CartDrawer`, `WishlistDrawer`, `Toast`, desktop mega-menus, search overlay, mobile drawer) via `next/dynamic(..., { ssr: false })`, convert `Footer` into a Server Component with thin client islands, prioritize only the primary hero garment image, bound `next.config.ts` responsive widths, and fix all WCAG AA contrast ratios and ARIA landmark/button semantics.

**Tech Stack:** Next.js 16.4 App Router, React 19, Tailwind CSS v4, TypeScript, Vitest + React Testing Library, Turborepo + pnpm (Windows PowerShell 5.1; separate chained commands with `;` and check `$LASTEXITCODE`).

---

### Task 126: Decouple `AuthContext` & Lazy-Load Global `StorefrontOverlays`

**Files:**
- Modify: `apps/web/context/AuthContext.tsx:1-10`
- Create: `apps/web/components/StorefrontOverlays.tsx`
- Modify: `apps/web/app/layout.tsx:1-112`
- Test: `apps/web/__tests__/storefront-overlays.test.tsx`

**Step 1: Write the failing test**

Create `apps/web/__tests__/storefront-overlays.test.tsx`:

```tsx
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import StorefrontOverlays from "@/components/StorefrontOverlays";

let mockCartDrawerOpen = false;
let mockToastMessage: string | null = null;
let mockWishlistDrawerOpen = false;

vi.mock("@/context/CartContext", () => ({
  useCart: () => ({
    isDrawerOpen: mockCartDrawerOpen,
    toastMessage: mockToastMessage,
  }),
}));

vi.mock("@/context/WishlistContext", () => ({
  useWishlist: () => ({
    isDrawerOpen: mockWishlistDrawerOpen,
  }),
}));

vi.mock("@/components/CartDrawer", () => ({
  default: () => <div data-testid="cart-drawer-mock">Cart Drawer Open</div>,
}));

vi.mock("@/components/WishlistDrawer", () => ({
  default: () => <div data-testid="wishlist-drawer-mock">Wishlist Drawer Open</div>,
}));

vi.mock("@/components/Toast", () => ({
  default: () => <div data-testid="toast-mock">Toast Visible</div>,
}));

describe("StorefrontOverlays lazy mounting", () => {
  beforeEach(() => {
    mockCartDrawerOpen = false;
    mockToastMessage = null;
    mockWishlistDrawerOpen = false;
  });

  it("renders nothing in the DOM when drawers and toast are inactive", () => {
    const { container } = render(<StorefrontOverlays />);
    expect(container).toBeEmptyDOMElement();
    expect(screen.queryByTestId("cart-drawer-mock")).not.toBeInTheDocument();
    expect(screen.queryByTestId("wishlist-drawer-mock")).not.toBeInTheDocument();
    expect(screen.queryByTestId("toast-mock")).not.toBeInTheDocument();
  });

  it("dynamically mounts CartDrawer, WishlistDrawer, and Toast when active", async () => {
    mockCartDrawerOpen = true;
    mockWishlistDrawerOpen = true;
    mockToastMessage = "Added item";

    render(<StorefrontOverlays />);

    await waitFor(() => {
      expect(screen.getByTestId("cart-drawer-mock")).toBeInTheDocument();
      expect(screen.getByTestId("wishlist-drawer-mock")).toBeInTheDocument();
      expect(screen.getByTestId("toast-mock")).toBeInTheDocument();
    });
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test __tests__/storefront-overlays.test.tsx`
Expected: FAIL because `@/components/StorefrontOverlays` does not exist yet.

**Step 3: Write minimal implementation**

1. Update `apps/web/context/AuthContext.tsx` line 6 so it imports directly from `@/lib/apiClient` (not `@/lib/api`):

```tsx
import { getApiBase } from "@/lib/apiClient";
```

2. Create `apps/web/components/StorefrontOverlays.tsx`:

```tsx
"use client";

import dynamic from "next/dynamic";
import { useCart } from "@/context/CartContext";
import { useWishlist } from "@/context/WishlistContext";

const CartDrawer = dynamic(() => import("@/components/CartDrawer"), {
  ssr: false,
});

const WishlistDrawer = dynamic(() => import("@/components/WishlistDrawer"), {
  ssr: false,
});

const Toast = dynamic(() => import("@/components/Toast"), {
  ssr: false,
});

/**
 * Defers CartDrawer, WishlistDrawer, and Toast client bundles until opened or triggered.
 */
export default function StorefrontOverlays() {
  const { isDrawerOpen: isCartOpen, toastMessage } = useCart();
  const { isDrawerOpen: isWishlistOpen } = useWishlist();

  if (!isCartOpen && !isWishlistOpen && !toastMessage) {
    return null;
  }

  return (
    <>
      {isCartOpen && <CartDrawer />}
      {isWishlistOpen && <WishlistDrawer />}
      {toastMessage && <Toast />}
    </>
  );
}
```

3. Update `apps/web/app/layout.tsx` lines 9–11 and 103–105 to replace the 3 eager overlay imports with `<StorefrontOverlays />`:

```tsx
import StorefrontOverlays from "@/components/StorefrontOverlays";
```

```tsx
              <Header />
              <main className="flex-1">{children}</main>
              <Footer />
              <StorefrontOverlays />
```

**Step 4: Run test to verify it passes**

Run: `pnpm --filter web test __tests__/storefront-overlays.test.tsx`
Expected: PASS (2 tests passed).

**Step 5: Commit**

```powershell
git add apps/web/context/AuthContext.tsx apps/web/components/StorefrontOverlays.tsx apps/web/app/layout.tsx apps/web/__tests__/storefront-overlays.test.tsx; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; git commit -m "perf(web): decouple AuthContext from api.ts and lazy-load global overlays"
```

---

### Task 127: Convert `Footer` to React Server Component & Fix Dark-Surface Contrast

**Files:**
- Modify: `apps/web/app/globals.css:11-57`
- Create: `apps/web/components/FooterNewsletter.tsx`
- Create: `apps/web/components/ScrollToTopButton.tsx`
- Modify: `apps/web/components/Footer.tsx:1-366`
- Test: `apps/web/__tests__/footer.test.tsx`

**Step 1: Write the failing test**

Create `apps/web/__tests__/footer.test.tsx`:

```tsx
import fs from "fs";
import path from "path";
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import Footer from "@/components/Footer";

describe("Footer RSC migration & WCAG AA dark-surface contrast", () => {
  it("renders Footer without a client directive so navigation links stay zero-JS SSR", () => {
    const src = fs.readFileSync(
      path.resolve(__dirname, "../components/Footer.tsx"),
      "utf8",
    );
    expect(src.trimStart().startsWith('"use client"')).toBe(false);
    expect(src).not.toMatch(/text-ctrl-red(?!\/)/);
    expect(src).not.toContain("text-paper/40");
    expect(src).not.toContain("text-paper/50");
  });

  it("handles newsletter subscription and scroll-to-top interactions", () => {
    const scrollToSpy = vi.fn();
    window.scrollTo = scrollToSpy;

    render(<Footer />);

    const emailInput = screen.getByLabelText("Email address for private drops");
    fireEvent.change(emailInput, { target: { value: "guest@clothes.com" } });
    fireEvent.submit(emailInput.closest("form")!);

    expect(screen.getByText("WELCOME10")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Scroll back to top of page" }));
    expect(scrollToSpy).toHaveBeenCalledWith({ top: 0, behavior: "smooth" });
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test __tests__/footer.test.tsx`
Expected: FAIL because `Footer.tsx` still has `"use client"`, `text-ctrl-red`, `text-paper/40`, and `text-paper/50`.

**Step 3: Write minimal implementation**

1. In `apps/web/app/globals.css`, add high-contrast `--accent-terracotta-on-dark` (`#e59985`, ~7.6:1 contrast on `#1a1a1a`) to `:root` and expose `terracotta-light` inside `@theme inline`:

```css
  --accent-terracotta: #a35c49;
  --accent-terracotta-dark: #8c4e3e;
  --accent-terracotta-on-dark: #e59985;
```

```css
  --color-terracotta: var(--accent-terracotta);
  --color-terracotta-dark: var(--accent-terracotta-dark);
  --color-terracotta-light: var(--accent-terracotta-on-dark);
```

2. Create `apps/web/components/FooterNewsletter.tsx`:

```tsx
"use client";

import { useState } from "react";

/**
 * Interactive capsule email subscription island inside the static RSC Footer.
 */
export default function FooterNewsletter() {
  const [email, setEmail] = useState("");
  const [isSubscribed, setIsSubscribed] = useState(false);

  const handleSubscribe = (e: React.FormEvent) => {
    e.preventDefault();
    if (email.trim() && email.includes("@")) {
      setIsSubscribed(true);
    }
  };

  return (
    <div className="lg:col-span-5 flex flex-col justify-between rounded-sm border border-paper/15 bg-paper/[0.03] p-6 sm:p-7 backdrop-blur-sm">
      <div>
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold uppercase tracking-widest text-terracotta-light">
            Private Client Capsule
          </span>
          <span className="text-[10px] font-medium text-paper/75">
            EST. PHNOM PENH
          </span>
        </div>
        <p className="mt-2 text-base font-medium text-paper">
          Receive Early Access &amp; Editorial Drops
        </p>
        <p className="mt-1.5 text-xs text-paper/75 leading-relaxed font-sans">
          Subscribe for private capsule drop alerts, priority restocks, and local styling advice. Enjoy 10% off your inaugural order.
        </p>
      </div>

      <div className="mt-5">
        {isSubscribed ? (
          <div className="rounded border border-sage/40 bg-sage/10 p-3.5 text-xs text-paper">
            <div className="flex items-center gap-2 text-emerald-300">
              <span>✓</span>
              <span className="font-semibold uppercase tracking-wider">
                Welcome to the Capsule
              </span>
            </div>
            <p className="mt-1 text-[11px] text-paper/85">
              Use code{" "}
              <strong className="text-paper underline tracking-wider font-bold">
                WELCOME10
              </strong>{" "}
              at checkout for 10% off.
            </p>
          </div>
        ) : (
          <form onSubmit={handleSubscribe} className="flex flex-col sm:flex-row gap-2">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Enter email for private drops..."
              aria-label="Email address for private drops"
              className="flex-1 rounded-none border border-paper/25 bg-paper/5 px-3.5 py-2.5 text-xs text-paper placeholder:text-paper/65 focus:border-paper focus:bg-paper/10 focus:outline-none transition-colors"
            />
            <button
              type="submit"
              className="type-label cursor-pointer whitespace-nowrap bg-paper px-5 py-2.5 text-xs tracking-wider text-ink hover:bg-terracotta-dark hover:text-paper transition-colors font-medium shrink-0"
            >
              Join Capsule
            </button>
          </form>
        )}
        <span className="mt-2.5 block text-[10px] text-paper/75">
          No spam. Unsubscribe anytime with one tap.
        </span>
      </div>
    </div>
  );
}
```

3. Create `apps/web/components/ScrollToTopButton.tsx`:

```tsx
"use client";

/**
 * Lightweight client button for smooth scrolling back to top of page.
 */
export default function ScrollToTopButton() {
  return (
    <button
      type="button"
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      className="type-label cursor-pointer text-xs text-paper/80 hover:text-paper hover:underline underline-offset-4 flex items-center gap-1.5 transition-colors"
      aria-label="Scroll back to top of page"
    >
      <span>Back to top</span>
      <span aria-hidden="true" className="text-sm">↑</span>
    </button>
  );
}
```

4. Refactor `apps/web/components/Footer.tsx`:
- Remove `"use client";` and `useState` / `scrollToTop`.
- Render `<FooterNewsletter />` and `<ScrollToTopButton />` inside the server-rendered `<footer>`.
- Upgrade all dark-background text contrast across all 4 columns and legal bar:
  - Replace `text-ctrl-red` on `#1a1a1a` (links, `KHQR` pill text, bullet icons) with `text-terracotta-light` (or solid badge `bg-ctrl-red text-paper` for the `KHQR` tag which already passes).
  - Replace every `text-paper/40`, `text-paper/50`, `text-paper/60` with `text-paper/75` or `text-paper/80`.
  - Keep `text-paper/75`, `text-paper/80`, `text-paper/90` untouched.

**Step 4: Run test to verify it passes**

Run: `pnpm --filter web test __tests__/footer.test.tsx`
Expected: PASS (2 tests passed).

**Step 5: Commit**

```powershell
git add apps/web/app/globals.css apps/web/components/FooterNewsletter.tsx apps/web/components/ScrollToTopButton.tsx apps/web/components/Footer.tsx apps/web/__tests__/footer.test.tsx; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; git commit -m "perf(web): convert Footer to RSC and fix dark-surface WCAG AA contrast"
```

---

### Task 128: Code-Split `Header` Overlays, Remove Logo `priority` & Label Primary `<nav>`

**Files:**
- Create: `apps/web/lib/catalog-links.ts`
- Create: `apps/web/components/header/HeaderSearchOverlay.tsx`
- Create: `apps/web/components/header/HeaderMegaMenu.tsx`
- Create: `apps/web/components/header/HeaderMobileDrawer.tsx`
- Modify: `apps/web/components/Header.tsx`
- Test: `apps/web/__tests__/header.test.tsx`

**Step 1: Write the failing test**

Create `apps/web/__tests__/header.test.tsx`:

```tsx
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import Header from "@/components/Header";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("@/context/CartContext", () => ({
  useCart: () => ({ itemCount: 2, isLoaded: true, openDrawer: vi.fn() }),
}));

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({ user: null, isLoaded: true }),
}));

vi.mock("@/context/WishlistContext", () => ({
  useWishlist: () => ({ itemCount: 1, isLoaded: true, openDrawer: vi.fn() }),
}));

vi.mock("@/components/header/HeaderSearchOverlay", () => ({
  default: ({ onClose }: { onClose: () => void }) => (
    <div data-testid="search-overlay">
      <button type="button" onClick={onClose}>Mock Close Search</button>
    </div>
  ),
}));

vi.mock("@/components/header/HeaderMegaMenu", () => ({
  default: ({ activeMenu }: { activeMenu: string }) => (
    <div data-testid="mega-menu">{activeMenu}</div>
  ),
}));

vi.mock("@/components/header/HeaderMobileDrawer", () => ({
  default: () => <div data-testid="mobile-drawer">Mobile Menu</div>,
}));

describe("Header code-splitting, LCP priority removal & primary nav landmark", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders primary nav landmark, crawlable category links, and omits preload priority on navbar logo", () => {
    render(<Header />);

    const nav = screen.getByRole("navigation", { name: "Primary navigation" });
    expect(nav).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Catalog" })).toHaveAttribute("href", "/catalog");
    expect(screen.queryByTestId("search-overlay")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mega-menu")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mobile-drawer")).not.toBeInTheDocument();

    const logoImg = screen.getByAltText("Clothes™ Logo");
    expect(logoImg).not.toHaveAttribute("fetchpriority", "high");
  });

  it("lazily mounts search overlay and mobile drawer only when triggered", async () => {
    render(<Header />);

    fireEvent.click(screen.getByRole("button", { name: "Search catalog" }));
    await waitFor(() => {
      expect(screen.getByTestId("search-overlay")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Open Navigation Menu" }));
    await waitFor(() => {
      expect(screen.getByTestId("mobile-drawer")).toBeInTheDocument();
    });
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test __tests__/header.test.tsx`
Expected: FAIL because `Header` does not have `aria-label="Primary navigation"`, still sets `priority` on the logo, and `@/components/header/*` files do not exist.

**Step 3: Write minimal implementation**

1. Create `apps/web/lib/catalog-links.ts`:

```ts
export type MegaMenuKey = "men" | "women" | "footwear" | null;

export interface CatalogFilterParams {
  audience?: string;
  dept?: string;
  subcategory?: string;
  search?: string;
  sort?: string;
}

/**
 * Builds canonical `/catalog` query URLs shared by primary nav links and overlays.
 */
export function buildCatalogHref(params: CatalogFilterParams): string {
  const searchParams = new URLSearchParams();
  if (params.audience) searchParams.set("audience", params.audience);
  if (params.dept) searchParams.set("dept", params.dept);
  if (params.subcategory) searchParams.set("subcategory", params.subcategory);
  if (params.search) searchParams.set("q", params.search);
  if (params.sort) searchParams.set("sort", params.sort);
  const queryString = searchParams.toString();
  return queryString ? `/catalog?${queryString}` : "/catalog";
}
```

2. Extract the three overlay components from `apps/web/components/Header.tsx` verbatim (preserving all existing markup, links, keyboard ESC/click-outside focus handling, and props):
   - `apps/web/components/header/HeaderSearchOverlay.tsx` (lines 132–234 from `Header.tsx`, self-contained with its own `searchQuery`, `searchInputRef`, `searchOverlayRef`, Escape & outside-click listeners, `onClose` & `router.push(buildCatalogHref({ search }))`).
   - `apps/web/components/header/HeaderMegaMenu.tsx` (lines 539–949 from `Header.tsx`, receiving `activeMenu`, `onCloseAll`, `onMouseEnter`, `onMouseLeave`).
   - `apps/web/components/header/HeaderMobileDrawer.tsx` (lines 954–1256 from `Header.tsx`, receiving `wishlistCount`, `isWishlistLoaded`, `onClose`, `onCloseAll`, `onOpenWishlist`).

3. Refactor `apps/web/components/Header.tsx`:
   - Dynamically import the 3 overlay panels via `next/dynamic(..., { ssr: false })`:
     ```tsx
     const HeaderSearchOverlay = dynamic(
       () => import("@/components/header/HeaderSearchOverlay"),
       { ssr: false },
     );
     const HeaderMegaMenu = dynamic(
       () => import("@/components/header/HeaderMegaMenu"),
       { ssr: false },
     );
     const HeaderMobileDrawer = dynamic(
       () => import("@/components/header/HeaderMobileDrawer"),
       { ssr: false },
     );
     ```
   - Keep only the sticky bar, lightweight `/` keyboard shortcut listener to set `isSearchOpen(true)`, crawlable `<nav aria-label="Primary navigation" ...>` `<Link>` items, and utility buttons.
   - Remove `priority` from `<Image src="/images/logoDevs.png" ... />` (`Header.tsx` line 274).

**Step 4: Run test to verify it passes**

Run: `pnpm --filter web test __tests__/header.test.tsx`
Expected: PASS (2 tests passed).

**Step 5: Commit**

```powershell
git add apps/web/lib/catalog-links.ts apps/web/components/header apps/web/components/Header.tsx apps/web/__tests__/header.test.tsx; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; git commit -m "perf(web): split Header overlays with next/dynamic and label primary nav landmark"
```

---

### Task 129: Optimize Hero LCP Preload, Trim `next.config.ts` `srcSet` Widths & Clean `robots.ts`

**Files:**
- Modify: `apps/web/components/ClothingRack.tsx:355-380`
- Modify: `apps/web/next.config.ts:1-25`
- Modify: `apps/web/app/robots.ts:1-28`
- Modify: `apps/web/__tests__/crawl-routes.test.ts:29-50`

**Step 1: Write the failing test**

In `apps/web/__tests__/crawl-routes.test.ts`, extend the `robots.ts` test and add a `next.config.ts` image config assertion:

```ts
  it("omits legacy non-RFC-9309 host directive and caps responsive srcSet widths", () => {
    const config = robots();
    expect(config).not.toHaveProperty("host");
    expect(webNextConfig.images?.deviceSizes).toEqual([640, 828, 1080, 1280, 1920]);
    expect(webNextConfig.images?.imageSizes).toEqual([32, 48, 96, 180, 280, 384]);
  });
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test __tests__/crawl-routes.test.ts`
Expected: FAIL because `robots()` returns `host` and `next.config.ts` does not define custom `deviceSizes` / `imageSizes`.

**Step 3: Write minimal implementation**

1. Update `apps/web/next.config.ts` `images` block:

```ts
  images: {
    formats: ["image/avif", "image/webp"],
    deviceSizes: [640, 828, 1080, 1280, 1920],
    imageSizes: [32, 48, 96, 180, 280, 384],
    remotePatterns: [
      { protocol: "https", hostname: "**" },
      { protocol: "http", hostname: "localhost" },
    ],
  },
```

2. Update `apps/web/app/robots.ts`: remove `host: siteUrl,`.
3. Update `apps/web/components/ClothingRack.tsx` hero `<Image>` (`currentIdx === 0`):

```tsx
                            <Image
                              src={product.thumbnail}
                              width={dims.width}
                              height={dims.height}
                              alt={`${product.title} on hanger`}
                              priority={currentIdx === 0}
                              fetchPriority={currentIdx === 0 ? "high" : undefined}
                              loading={
                                currentIdx === 0
                                  ? undefined
                                  : currentIdx < 2
                                    ? "eager"
                                    : "lazy"
                              }
                              className="garment-img"
                              sizes="(min-width: 1024px) 280px, (min-width: 768px) 240px, 200px"
                            />
```

**Step 4: Run test to verify it passes**

Run: `pnpm --filter web test __tests__/crawl-routes.test.ts`
Expected: PASS (5 tests passed).

**Step 5: Commit**

```powershell
git add apps/web/next.config.ts apps/web/app/robots.ts apps/web/components/ClothingRack.tsx apps/web/__tests__/crawl-routes.test.ts; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; git commit -m "perf(web): optimize LCP fetchPriority, bound srcSet widths, and clean RFC 9309 robots.ts"
```

---

### Task 130: Fix `ClothingRack` Capsule ARIA Semantics, Light Contrast & Nested Landmark

**Files:**
- Modify: `apps/web/components/ClothingRack.tsx:215-280,395-436`
- Test: `apps/web/__tests__/clothing-rack-a11y.test.tsx`

**Step 1: Write the failing test**

Create `apps/web/__tests__/clothing-rack-a11y.test.tsx`:

```tsx
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import ClothingRack from "@/components/ClothingRack";
import { Product } from "@/types";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

const sampleProducts: Product[] = [
  {
    id: 26,
    slug: "washed-black-wide-denim",
    title: "Washed Black Wide Denim",
    description: "Wide denim",
    price: 68,
    stock: 10,
    thumbnail: "/collection/rack-black-denim.webp",
    category: "Bottoms",
  },
];

describe("ClothingRack accessibility compliance", () => {
  it("uses group + aria-pressed toggle buttons without orphan tab roles, avoids nested footer, and preserves AA contrast", () => {
    const { container } = render(<ClothingRack products={sampleProducts} />);

    expect(screen.queryAllByRole("tab")).toHaveLength(0);
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();

    const group = screen.getByRole("group", { name: "Collection capsules" });
    expect(group).toBeInTheDocument();

    const activeBtn = screen.getByRole("button", { name: /Wardrobe Essentials/i });
    expect(activeBtn).toHaveAttribute("aria-pressed", "true");

    expect(container.querySelector("section footer")).toBeNull();
    expect(container.innerHTML).not.toContain("text-ink-soft/70");
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test __tests__/clothing-rack-a11y.test.tsx`
Expected: FAIL because `ClothingRack` currently renders `role="tablist"` / `role="tab"`, nested `<footer>`, and `text-ink-soft/70`.

**Step 3: Write minimal implementation**

Update `apps/web/components/ClothingRack.tsx`:
1. Capsule eyebrow badge (line ~220): use `text-terracotta-dark` (`#8c4e3e`, > 5.8:1 on light canvas) instead of `text-terracotta`.
2. Capsule button bar (lines ~235–272):
   - Replace `role="tablist"` with `role="group"`.
   - Remove `role="tab"` and `aria-selected={isActive}`, and add `aria-pressed={isActive}`.
   - Change `isActive ? "text-white/70" : "text-ink-soft/70"` -> `isActive ? "text-white/85" : "text-ink-soft"`.
3. Atmospheric hint container (lines ~420–435): replace `<footer className="...">...</footer>` inside `<section>` with `<div className="flex flex-col items-center justify-center pb-2 pt-2 gap-2 relative z-10">...</div>`.

**Step 4: Run test to verify it passes**

Run: `pnpm --filter web test __tests__/clothing-rack-a11y.test.tsx`
Expected: PASS (1 test passed).

**Step 5: Commit**

```powershell
git add apps/web/components/ClothingRack.tsx apps/web/__tests__/clothing-rack-a11y.test.tsx; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; git commit -m "fix(a11y): fix ClothingRack capsule ARIA semantics, contrast, and nested landmark"
```

---

### Task 131: Full Verification, Bundle Audit & Production `next start` Check

**Files:**
- Modify: `docs/plans/task.md` (mark Tasks 126–131 `Complete` as each finishes)

**Step 1: Run full workspace tests, typecheck, and lint**

Run:
```powershell
pnpm --filter web test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm --filter admin test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm lint; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```
Expected: All unit tests pass, `typecheck` 4/4 passes, `lint` 3/3 passes with 0 errors and 0 warnings.

**Step 2: Run sequential production build (`--concurrency=1`)**

Run:
```powershell
pnpm exec turbo run build --concurrency=1; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```
Expected: `admin:build` and `web:build` both exit `0`.

**Step 3: Measure production root layout chunk & HTML weight on isolated `next start` (`:3013`)**

Run a short Node verification script spawning `node_modules/next/dist/bin/next start -p 3013` and cleanly killing it afterward:
- Assert `layout-*.js` size decreased substantially below `69.6 KB`.
- Assert `/` returns `200`, `x-robots-tag: null`, `role="tablist"` count = `0`, nested `<section> ... <footer>` count = `0`, hero garment image has `fetchPriority="high"`, and HTML byte size decreased below `153.9 KB`.
- Ensure `apps/admin/next-env.d.ts` has zero leftover diff (`git status -sb` clean).

**Step 4: Update `docs/plans/task.md` and commit**

```powershell
git add docs/plans/task.md; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; git commit -m "chore(plans): mark CWV performance and accessibility Tasks 126-131 complete"
```
