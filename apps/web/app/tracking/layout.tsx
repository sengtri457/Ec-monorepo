import type { Metadata } from "next";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Order Tracking",
  ...NO_INDEX_METADATA,
};

export default function TrackingLayout({ children }: { children: React.ReactNode }) {
  return children;
}
