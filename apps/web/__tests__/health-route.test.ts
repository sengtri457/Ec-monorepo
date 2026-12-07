import { describe, it, expect } from "vitest";
import { GET } from "@/app/api/health/route";

describe("web /api/health route", () => {
  it("returns HTTP 200 without calling backend services", async () => {
    const res = await GET();
    expect(res.status).toBe(200);
    const body = await res.json();
    expect(body).toEqual({ app: "web", status: "healthy" });
  });
});
