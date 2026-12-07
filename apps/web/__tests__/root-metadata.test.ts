import { describe, it, expect, vi } from "vitest";

vi.mock("next/font/google", () => ({
  Plus_Jakarta_Sans: () => ({ variable: "--font-heading" }),
  Inter: () => ({ variable: "--font-sans" }),
}));

vi.mock("@/app/globals.css", () => ({}));
vi.mock("@/context/CartContext", () => ({ CartProvider: ({ children }: { children: unknown }) => children }));
vi.mock("@/context/AuthContext", () => ({ AuthProvider: ({ children }: { children: unknown }) => children }));
vi.mock("@/context/WishlistContext", () => ({ WishlistProvider: ({ children }: { children: unknown }) => children }));
vi.mock("@/components/Header", () => ({ default: () => null }));
vi.mock("@/components/Footer", () => ({ default: () => null }));
vi.mock("@/components/Toast", () => ({ default: () => null }));
vi.mock("@/components/CartDrawer", () => ({ default: () => null }));
vi.mock("@/components/WishlistDrawer", () => ({ default: () => null }));
vi.mock("@/components/ClothingRack", () => ({ default: () => null }));
vi.mock("@/components/PiecesList", () => ({ default: () => null }));
vi.mock("@/app/wishlist/WishlistClient", () => ({ default: () => null }));

import { metadata as rootMetadata, viewport } from "@/app/layout";
import { metadata as homeMetadata } from "@/app/page";
import { metadata as wishlistMetadata } from "@/app/wishlist/page";
import manifest from "@/app/manifest";
import { metadata as cartMetadata } from "@/app/cart/layout";
import { metadata as checkoutMetadata } from "@/app/checkout/layout";
import { metadata as loginMetadata } from "@/app/login/layout";
import { metadata as profileMetadata } from "@/app/profile/layout";
import { metadata as riderMetadata } from "@/app/rider/layout";
import { metadata as trackingMetadata } from "@/app/tracking/layout";
import { metadata as authMetadata } from "@/app/auth/layout";
import { metadata as invoiceMetadata } from "@/app/invoice/[orderId]/page";

describe("root and private route metadata contracts", () => {
  it("defines metadataBase, title template, OpenGraph, Twitter card, and viewport without leaking canonical/og:url", () => {
    expect(rootMetadata.metadataBase).toBeInstanceOf(URL);
    expect(rootMetadata.alternates?.canonical).toBeUndefined();
    expect(rootMetadata.openGraph?.url).toBeUndefined();
    expect(rootMetadata.openGraph?.siteName).toBe("Clothes™");
    expect(rootMetadata.openGraph?.images).toBeTruthy();
    const twitter = rootMetadata.twitter as { card?: string } | undefined;
    expect(twitter?.card).toBe("summary_large_image");
    expect(viewport.width).toBe("device-width");
    expect(viewport.initialScale).toBe(1);
    expect(viewport.userScalable).toBeUndefined();
  });

  it("sets canonical and og:url specifically on Home page metadata", () => {
    expect(homeMetadata.alternates?.canonical).toBe("/");
    expect(homeMetadata.openGraph?.url).toBe("/");
  });

  it("marks private transactional, wishlist, and auth routes as noindex", () => {
    const privateMetas = [
      cartMetadata,
      checkoutMetadata,
      loginMetadata,
      profileMetadata,
      riderMetadata,
      trackingMetadata,
      authMetadata,
      invoiceMetadata,
      wishlistMetadata,
    ];
    for (const meta of privateMetas) {
      expect(meta.robots).toEqual({ index: false, follow: false });
    }
    expect(String(wishlistMetadata.title)).not.toContain("Clothes™");
  });

  it("exposes valid web app manifest metadata", () => {
    const data = manifest();
    expect(data.start_url).toBe("/");
    expect(data.icons?.length).toBeGreaterThanOrEqual(2);
  });
});
