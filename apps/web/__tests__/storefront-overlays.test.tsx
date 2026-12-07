import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor, cleanup } from "@testing-library/react";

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

  afterEach(() => {
    cleanup();
  });

  it("renders nothing in the DOM when drawers and toast are inactive", () => {
    const { container } = render(<StorefrontOverlays />);
    expect(container.innerHTML).toBe("");
    expect(screen.queryByTestId("cart-drawer-mock")).toBeNull();
    expect(screen.queryByTestId("wishlist-drawer-mock")).toBeNull();
    expect(screen.queryByTestId("toast-mock")).toBeNull();
  });

  it("dynamically mounts CartDrawer, WishlistDrawer, and Toast when active", async () => {
    mockCartDrawerOpen = true;
    mockWishlistDrawerOpen = true;
    mockToastMessage = "Added item";

    render(<StorefrontOverlays />);

    await waitFor(() => {
      expect(screen.getByTestId("cart-drawer-mock")).toBeTruthy();
      expect(screen.getByTestId("wishlist-drawer-mock")).toBeTruthy();
      expect(screen.getByTestId("toast-mock")).toBeTruthy();
    });
  });
});
