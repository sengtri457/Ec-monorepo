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

import { metadata as rootMetadata } from "@/app/layout";
import { metadata as cartMetadata } from "@/app/cart/layout";
import { metadata as checkoutMetadata } from "@/app/checkout/layout";
import { metadata as loginMetadata } from "@/app/login/layout";
import { metadata as profileMetadata } from "@/app/profile/layout";
import { metadata as riderMetadata } from "@/app/rider/layout";
import { metadata as trackingMetadata } from "@/app/tracking/layout";
import { metadata as authMetadata } from "@/app/auth/layout";
import { metadata as invoiceMetadata } from "@/app/invoice/[orderId]/page";

describe("root and private route metadata contracts", () => {
  it("defines metadataBase, title template, canonical, OpenGraph, and Twitter card", () => {
    expect(rootMetadata.metadataBase).toBeInstanceOf(URL);
    expect(rootMetadata.alternates?.canonical).toBe("/");
    expect(rootMetadata.openGraph?.siteName).toBe("Clothes™");
    expect(rootMetadata.openGraph?.images).toBeTruthy();
    const twitter = rootMetadata.twitter as { card?: string } | undefined;
    expect(twitter?.card).toBe("summary_large_image");
  });

  it("marks private transactional and auth routes as noindex", () => {
    const privateMetas = [
      cartMetadata,
      checkoutMetadata,
      loginMetadata,
      profileMetadata,
      riderMetadata,
      trackingMetadata,
      authMetadata,
      invoiceMetadata,
    ];
    for (const meta of privateMetas) {
      expect(meta.robots).toEqual({ index: false, follow: false });
    }
  });
});
