import type { Metadata } from "next";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Sign In",
  ...NO_INDEX_METADATA,
};

export default function LoginLayout({ children }: { children: React.ReactNode }) {
  return children;
}
