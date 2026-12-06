import { describe, it, expect, vi } from "vitest";

vi.mock("@/app/globals.css", () => ({}));
vi.mock("@/components/Providers", () => ({
  Providers: ({ children }: { children: unknown }) => children,
}));

import { metadata as adminMetadata } from "@/app/layout";
import adminRobots from "@/app/robots";
import adminNextConfig from "@/next.config";

describe("admin layout metadata", () => {
  it("prevents search engines from indexing the admin console", () => {
    expect(adminMetadata.robots).toEqual({ index: false, follow: false });
  });

  it("blocks all crawlers via robots.txt and X-Robots-Tag response header", async () => {
    const robotsConfig = adminRobots();
    const rule = Array.isArray(robotsConfig.rules) ? robotsConfig.rules[0] : robotsConfig.rules;
    expect(rule.disallow).toBe("/");

    const headers = (await adminNextConfig.headers?.()) || [];
    const rootRule = headers.find((entry) => entry.source === "/(.*)");
    expect(rootRule?.headers).toEqual(
      expect.arrayContaining([{ key: "X-Robots-Tag", value: "noindex, nofollow" }])
    );
  });
});
