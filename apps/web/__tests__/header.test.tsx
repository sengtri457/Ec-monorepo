import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";

vi.mock("next/dynamic", () => ({
  default: (
    loader: () => Promise<{ default: React.ComponentType<Record<string, unknown>> }>,
  ) => {
    const LazyComp = React.lazy(loader);
    return function DynamicMock(props: Record<string, unknown>) {
      return (
        <React.Suspense fallback={null}>
          <LazyComp {...props} />
        </React.Suspense>
      );
    };
  },
}));

vi.mock("next/image", () => ({
  default: ({
    src,
    alt,
    priority,
    fetchPriority,
    fill: _fill,
    ...rest
  }: {
    src: string;
    alt: string;
    priority?: boolean;
    fetchPriority?: "auto" | "high" | "low";
    fill?: boolean;
    [key: string]: unknown;
  }) => {
    void _fill;
    const resolvedFetchPriority = fetchPriority ?? (priority ? "high" : undefined);
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt={alt} fetchPriority={resolvedFetchPriority} {...rest} />;
  },
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    [key: string]: unknown;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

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
      <button type="button" onClick={onClose}>
        Mock Close Search
      </button>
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

import Header from "@/components/Header";

describe("Header code-splitting, LCP priority removal & primary nav landmark", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders primary nav landmark, crawlable category links, and omits preload priority on navbar logo", () => {
    render(<Header />);

    const nav = screen.getByRole("navigation", { name: "Primary navigation" });
    expect(nav).toBeTruthy();
    expect(screen.getByRole("link", { name: "Catalog" }).getAttribute("href")).toBe("/catalog");
    expect(screen.queryByTestId("search-overlay")).toBeNull();
    expect(screen.queryByTestId("mega-menu")).toBeNull();
    expect(screen.queryByTestId("mobile-drawer")).toBeNull();

    const logoImg = screen.getByAltText("Clothes™ Logo");
    expect(logoImg.getAttribute("fetchpriority")).toBeNull();
  });

  it("lazily mounts search overlay and mobile drawer only when triggered", async () => {
    render(<Header />);

    fireEvent.click(screen.getByRole("button", { name: "Search catalog" }));
    await waitFor(() => {
      expect(screen.getByTestId("search-overlay")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "Open Navigation Menu" }));
    await waitFor(() => {
      expect(screen.getByTestId("mobile-drawer")).toBeTruthy();
    });
  });
});
