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
