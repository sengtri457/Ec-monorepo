import type { Metadata } from "next";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Choose New Password",
  ...NO_INDEX_METADATA,
};

export default function ResetPasswordLayout({ children }: { children: React.ReactNode }) {
  return children;
}
