import { describe, it, expect, vi } from "vitest";

vi.mock("@/app/globals.css", () => ({}));
vi.mock("@/components/Providers", () => ({
  Providers: ({ children }: { children: unknown }) => children,
}));

import { metadata as adminMetadata } from "@/app/layout";

describe("admin layout metadata", () => {
  it("prevents search engines from indexing the admin console", () => {
    expect(adminMetadata.robots).toEqual({ index: false, follow: false });
  });
});
