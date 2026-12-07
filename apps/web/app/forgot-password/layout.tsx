import type { Metadata } from "next";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Forgot Password",
  ...NO_INDEX_METADATA,
};

export default function ForgotPasswordLayout({ children }: { children: React.ReactNode }) {
  return children;
}
