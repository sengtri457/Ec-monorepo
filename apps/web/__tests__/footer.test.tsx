import fs from "fs";
import path from "path";
import React from "react";
import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";

vi.mock("next/image", () => ({
  default: ({
    src,
    alt,
    fill: _fill,
    priority: _priority,
    ...rest
  }: {
    src: string;
    alt: string;
    fill?: boolean;
    priority?: boolean;
    [key: string]: unknown;
  }) => {
    void _fill;
    void _priority;
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt={alt} {...rest} />;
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

import Footer from "@/components/Footer";

describe("Footer RSC migration & WCAG AA dark-surface contrast", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders Footer without a client directive and avoids low-contrast dark-surface classes", () => {
    const src = fs.readFileSync(
      path.resolve(__dirname, "../components/Footer.tsx"),
      "utf8",
    );
    expect(src.trimStart().startsWith('"use client"')).toBe(false);
    expect(src).not.toMatch(/text-ctrl-red\b/);
    expect(src).not.toContain("text-paper/40");
    expect(src).not.toContain("text-paper/50");
    expect(src).not.toContain("text-paper/60");
  });

  it("handles newsletter subscription and scroll-to-top interactions", () => {
    const scrollToSpy = vi.fn();
    window.scrollTo = scrollToSpy;

    render(<Footer />);

    const emailInput = screen.getByLabelText("Email address for private drops");
    fireEvent.change(emailInput, { target: { value: "guest@clothes.com" } });
    fireEvent.submit(emailInput.closest("form")!);

    expect(screen.getByText("Welcome to the Capsule")).toBeTruthy();
    expect(screen.queryByText(/WELCOME10/i)).toBeNull();

    fireEvent.click(
      screen.getByRole("button", { name: "Scroll back to top of page" }),
    );
    expect(scrollToSpy).toHaveBeenCalledWith({ top: 0, behavior: "smooth" });
  });
});
