import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  DEFAULT_PRODUCT_IMAGE_DIMENSIONS,
  getProductImageDimensions,
  getRackFrameAspectRatio,
} from "@/lib/image-dimensions";
import { transformDjangoProduct } from "@/lib/api";
import { createSwingSystem } from "@/lib/swing-system";

describe("image-dimensions & transformDjangoProduct integration", () => {
  it("returns exact natural dimensions for local assets and handles query strings", () => {
    expect(getProductImageDimensions("/collection/rack-black-denim.webp")).toEqual({
      width: 443,
      height: 1103,
    });
    expect(getProductImageDimensions("/collection/rack-khaki-chino.webp?v=2")).toEqual({
      width: 427,
      height: 1113,
    });
    expect(getProductImageDimensions("/products/shoe-nitro-runner.webp")).toEqual({
      width: 1024,
      height: 1024,
    });
  });

  it("honors positive explicit dimension overrides and falls back cleanly for unknown URLs", () => {
    expect(
      getProductImageDimensions("/collection/rack-black-denim.webp", 500, 900),
    ).toEqual({ width: 500, height: 900 });
    expect(getProductImageDimensions("/unknown/custom.webp")).toEqual(
      DEFAULT_PRODUCT_IMAGE_DIMENSIONS,
    );
    expect(getProductImageDimensions(null)).toEqual(
      DEFAULT_PRODUCT_IMAGE_DIMENSIONS,
    );
  });

  it("clamps rack frame aspect ratios between 0.46 and 0.85", () => {
    expect(getRackFrameAspectRatio({ width: 443, height: 1103 })).toBe(0.46);
    expect(getRackFrameAspectRatio({ width: 427, height: 1113 })).toBe(0.46);
    expect(getRackFrameAspectRatio({ width: 722, height: 1003 })).toBe(0.7198);
    expect(getRackFrameAspectRatio({ width: 1024, height: 1024 })).toBe(0.85);
  });

  it("populates imageWidth and imageHeight in transformDjangoProduct for known thumbnails", () => {
    const product = transformDjangoProduct({
      id: 26,
      slug: "washed-black-wide-denim",
      title: "Washed Black Wide Denim",
      price: "68.00",
      thumbnail: "/collection/rack-black-denim.webp",
      total_stock: 15,
    });

    expect(product.imageWidth).toBe(443);
    expect(product.imageHeight).toBe(1103);
  });
});

describe("createSwingSystem on-demand rAF behavior", () => {
  const originalRaf = globalThis.requestAnimationFrame;
  const originalCancelRaf = globalThis.cancelAnimationFrame;
  const originalMatchMedia = window.matchMedia;

  beforeEach(() => {
    vi.restoreAllMocks();
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query === "(hover: hover) and (pointer: fine)",
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
  });

  afterEach(() => {
    globalThis.requestAnimationFrame = originalRaf;
    globalThis.cancelAnimationFrame = originalCancelRaf;
    window.matchMedia = originalMatchMedia;
  });

  it("does not start rAF on init when entrance/draught are false, wakes on push, and stops when settled", () => {
    document.body.innerHTML = `
      <div id="rack">
        <div data-cell="true">
          <span data-swing="true"></span>
          <span data-shadow="true"></span>
        </div>
      </div>
    `;
    const container = document.getElementById("rack")!;

    let nextId = 1;
    const queued = new Map<number, FrameRequestCallback>();
    const rafSpy = vi.fn((cb: FrameRequestCallback) => {
      const id = nextId++;
      queued.set(id, cb);
      return id;
    });
    const cancelSpy = vi.fn((id: number) => {
      queued.delete(id);
    });

    globalThis.requestAnimationFrame = rafSpy as unknown as typeof requestAnimationFrame;
    globalThis.cancelAnimationFrame = cancelSpy;

    const swingEl = container.querySelector<HTMLElement>("[data-swing]")!;
    const shadowEl = container.querySelector<HTMLElement>("[data-shadow]")!;

    const system = createSwingSystem(container, {
      entrance: false,
      draught: false,
      stiffness: 60,
      damping: 20,
    });

    expect(rafSpy).not.toHaveBeenCalled();

    let now = 1000;
    vi.spyOn(performance, "now").mockImplementation(() => now);

    system.push(0, 28);
    expect(rafSpy).toHaveBeenCalledTimes(1);

    let frames = 0;
    while (queued.size > 0 && frames < 120) {
      const [[id, cb]] = Array.from(queued.entries());
      queued.delete(id);
      now += 16;
      cb(now);
      frames++;
    }

    expect(frames).toBeGreaterThan(1);
    expect(frames).toBeLessThan(120);
    expect(queued.size).toBe(0);
    expect(swingEl.style.transform).toBe("");
    expect(shadowEl.style.transform).toBe("");

    system.destroy();
  });
});
