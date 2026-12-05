import type { Metadata } from "next";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Shopping Bag",
  ...NO_INDEX_METADATA,
};

export default function CartLayout({ children }: { children: React.ReactNode }) {
  return children;
}
