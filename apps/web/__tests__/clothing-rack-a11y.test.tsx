import React from "react";
import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("next/image", () => ({
  default: ({
    src,
    alt,
    priority,
    fetchPriority,
    fill: _fill,
    ...rest
  }: {
    src: string;
    alt: string;
    priority?: boolean;
    fetchPriority?: "auto" | "high" | "low";
    fill?: boolean;
    [key: string]: unknown;
  }) => {
    void _fill;
    const resolvedFetchPriority = fetchPriority ?? (priority ? "high" : undefined);
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt={alt} fetchPriority={resolvedFetchPriority} {...rest} />;
  },
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    [key: string]: unknown;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

import ClothingRack from "@/components/ClothingRack";
import { Product } from "@/types";

const sampleProducts: Product[] = [
  {
    id: 26,
    slug: "washed-black-wide-denim",
    title: "Washed Black Wide Denim",
    description: "Wide denim",
    price: 68,
    stock: 10,
    thumbnail: "/collection/rack-black-denim.webp",
    category: "Bottoms",
  },
];

describe("ClothingRack accessibility compliance", () => {
  afterEach(() => {
    cleanup();
  });

  it("uses group + aria-pressed toggle buttons without orphan tab roles, avoids nested footer, and preserves AA contrast", () => {
    const { container } = render(<ClothingRack products={sampleProducts} />);

    expect(screen.queryAllByRole("tab")).toHaveLength(0);
    expect(screen.queryByRole("tablist")).toBeNull();

    const group = screen.getByRole("group", { name: "Collection capsules" });
    expect(group).toBeTruthy();

    const activeBtn = screen.getByRole("button", { name: /Wardrobe Essentials/i });
    expect(activeBtn.getAttribute("aria-pressed")).toBe("true");

    expect(container.querySelector("section footer")).toBeNull();
    expect(container.innerHTML).not.toContain("text-ink-soft/70");

    const heroImgs = screen.getAllByAltText("Washed Black Wide Denim on hanger");
    expect(heroImgs[0].getAttribute("fetchpriority")).toBe("high");
  });
});
