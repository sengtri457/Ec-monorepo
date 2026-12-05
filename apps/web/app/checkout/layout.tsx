import type { Metadata } from "next";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Checkout",
  ...NO_INDEX_METADATA,
};

export default function CheckoutLayout({ children }: { children: React.ReactNode }) {
  return children;
}
