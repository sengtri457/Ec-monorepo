import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import { ProductForm } from "@/components/products/ProductForm";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("@/lib/api/catalogApi", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api/catalogApi")>(
    "@/lib/api/catalogApi"
  );
  return {
    ...actual,
    fetchCategories: vi.fn().mockResolvedValue([
      { id: 1, name: "Clothes", slug: "clothes", department: "clothes" },
      { id: 2, name: "Shoes", slug: "shoes", department: "shoes" },
    ]),
  };
});

describe("ProductForm taxonomy alignment", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("uses clothes/shoes/accessories for department and men/women/kids/unisex/all for audience", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<ProductForm onSubmit={onSubmit} />);

    const selects = screen.getAllByRole("combobox");
    // [0] Category, [1] Department, [2] Audience
    const departmentSelect = selects[1] as HTMLSelectElement;
    const audienceSelect = selects[2] as HTMLSelectElement;

    const deptValues = Array.from(departmentSelect.options).map((o) => o.value);
    const audienceValues = Array.from(audienceSelect.options).map((o) => o.value);

    expect(deptValues).toEqual(
      expect.arrayContaining(["clothes", "shoes", "accessories", "all"])
    );
    expect(deptValues).not.toContain("men");

    expect(audienceValues).toEqual(
      expect.arrayContaining(["all", "men", "women", "kids", "unisex"])
    );
    expect(audienceValues).not.toContain("adult");

    fireEvent.change(
      screen.getByPlaceholderText(/Classic Organic Cotton/i),
      { target: { value: "Linen Shirt" } }
    );
    fireEvent.submit(
      screen.getByRole("button", { name: /Publish Product/i }).closest("form")!
    );

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    const submitted = onSubmit.mock.calls[0][0];
    expect(["clothes", "shoes", "accessories", "all"]).toContain(submitted.department);
    expect(["all", "men", "women", "kids", "unisex"]).toContain(submitted.audience);
  });
});
