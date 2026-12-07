import type { Metadata } from "next";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Courier Dispatch Portal",
  ...NO_INDEX_METADATA,
};

export default function RiderLayout({ children }: { children: React.ReactNode }) {
  return children;
}
