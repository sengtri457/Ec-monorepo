import type { Metadata } from "next";
import WishlistClient from "./WishlistClient";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Saved Wishlist",
  description:
    "Review your saved wardrobe edit and ready-to-order pieces.",
  ...NO_INDEX_METADATA,
};

export default function WishlistPage() {
  return <WishlistClient />;
}
