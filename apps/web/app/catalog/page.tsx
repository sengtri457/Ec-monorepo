import type { Metadata } from "next";
import Link from "next/link";
import { fetchCatalogProducts } from "@/lib/api";
import CatalogClient from "@/components/CatalogClient";
import JsonLd from "@/components/JsonLd";
import { buildBreadcrumbJsonLd, buildCollectionPageJsonLd, SITE_NAME } from "@/lib/seo";
import type { Audience, Department, Subcategory } from "@/types";

export const revalidate = 60;

const AUDIENCE_LABELS: Record<string, string> = {
  men: "Men's",
  women: "Women's",
  kids: "Kids'",
  unisex: "Unisex",
};

const DEPT_LABELS: Record<string, string> = {
  clothes: "Clothing",
  shoes: "Shoes & Trainers",
  accessories: "Accessories",
};

interface CatalogSearchParams {
  audience?: string;
  dept?: string;
  department?: string;
  subcategory?: string;
  q?: string;
  search?: string;
  sort?: string;
}

export async function generateMetadata({
  searchParams,
}: {
  searchParams?: Promise<CatalogSearchParams>;
}): Promise<Metadata> {
  const resolved = searchParams ? await searchParams : {};
  const audienceKey = resolved.audience?.toLowerCase();
  const deptKey = (resolved.dept || resolved.department)?.toLowerCase();
  const audienceLabel = audienceKey ? AUDIENCE_LABELS[audienceKey] : undefined;
  const deptLabel = deptKey ? DEPT_LABELS[deptKey] : undefined;

  const ogQuery = new URLSearchParams();
  if (audienceLabel && audienceKey) ogQuery.set("audience", audienceKey);
  if (deptLabel && deptKey) ogQuery.set("dept", deptKey);
  if (resolved.subcategory && resolved.subcategory !== "all") {
    ogQuery.set("subcategory", resolved.subcategory);
  }
  const ogQs = ogQuery.toString();
  const ogUrl = ogQs ? `/catalog?${ogQs}` : "/catalog";

  const heading = [audienceLabel, deptLabel].filter(Boolean).join(" ") || "All Products";
  const description =
    heading === "All Products"
      ? "Browse our complete collection of essentials, knitwear, footwear, and accessories with nationwide Cambodia delivery."
      : `Shop ${heading} essentials from ${SITE_NAME} with express Phnom Penh and nationwide Cambodia delivery.`;

  return {
    title: heading,
    description,
    alternates: {
      canonical: "/catalog",
    },
    openGraph: {
      type: "website",
      locale: "en_US",
      url: ogUrl,
      siteName: SITE_NAME,
      title: `${heading} | ${SITE_NAME}`,
      description,
      images: [
        {
          url: "/opengraph-image",
          width: 1200,
          height: 630,
          type: "image/png",
          alt: `${heading} - ${SITE_NAME}`,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: `${heading} | ${SITE_NAME}`,
      description,
      images: [
        {
          url: "/opengraph-image",
          alt: `${heading} - ${SITE_NAME}`,
        },
      ],
    },
  };
}

export default async function CatalogPage({
  searchParams,
}: {
  searchParams?: Promise<CatalogSearchParams>;
}) {
  const resolved = searchParams ? await searchParams : {};
  const rawAudience = resolved.audience?.toLowerCase() || "all";
  const rawDept = (resolved.dept || resolved.department)?.toLowerCase() || "all";
  const rawSub = resolved.subcategory?.toLowerCase() || "all";
  const initialSearch = (resolved.q || resolved.search || "").trim();
  const rawSort = resolved.sort;

  const initialAudience: Audience = ["all", "men", "women", "kids", "unisex"].includes(rawAudience)
    ? (rawAudience as Audience)
    : "all";
  const initialDepartment: Department = ["all", "clothes", "shoes", "accessories"].includes(rawDept)
    ? (rawDept as Department)
    : "all";
  const initialSubcategory = (rawSub || "all") as Subcategory;
  const initialSort: "featured" | "price-asc" | "price-desc" =
    rawSort === "price-asc" || rawSort === "price-desc" || rawSort === "featured"
      ? rawSort
      : "featured";

  const audienceLabel = initialAudience !== "all" ? AUDIENCE_LABELS[initialAudience] : undefined;
  const deptLabel = initialDepartment !== "all" ? DEPT_LABELS[initialDepartment] : undefined;
  const heading = [audienceLabel, deptLabel].filter(Boolean).join(" ") || "All Products";
  const displayTitle = heading === "All Products" ? "Complete Collection" : heading;

  const allProducts = await fetchCatalogProducts();
  const filteredProducts = allProducts.filter((product) => {
    const query = initialSearch.toLowerCase();
    const matchesSearch =
      !query ||
      product.title.toLowerCase().includes(query) ||
      product.description.toLowerCase().includes(query) ||
      (product.category && product.category.toLowerCase().includes(query)) ||
      (product.fabric && product.fabric.toLowerCase().includes(query)) ||
      (product.subcategory && product.subcategory.toLowerCase().includes(query));

    const matchesAudience =
      initialAudience === "all" ||
      product.audience === initialAudience ||
      product.audience === "unisex";
    const matchesDepartment =
      initialDepartment === "all" || product.department === initialDepartment;
    const matchesSubcategory =
      initialSubcategory === "all" || product.subcategory === initialSubcategory;

    return matchesSearch && matchesAudience && matchesDepartment && matchesSubcategory;
  });

  const activeQuery = new URLSearchParams();
  if (initialAudience !== "all") activeQuery.set("audience", initialAudience);
  if (initialDepartment !== "all") activeQuery.set("dept", initialDepartment);
  if (initialSubcategory !== "all") activeQuery.set("subcategory", initialSubcategory);
  const catalogPath = activeQuery.toString() ? `/catalog?${activeQuery.toString()}` : "/catalog";

  const breadcrumbs = [
    { name: "Home", path: "/" },
    { name: "Catalog", path: "/catalog" },
  ];

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <JsonLd data={buildBreadcrumbJsonLd(breadcrumbs)} />
      <JsonLd data={buildCollectionPageJsonLd(displayTitle, catalogPath, filteredProducts)} />
      {/* Breadcrumbs */}
      <nav aria-label="Breadcrumb" className="mb-6 flex items-center gap-2 text-xs text-ink-soft">
        <Link href="/" className="hover:text-ink transition-colors underline underline-offset-4 decoration-ctrl-red">
          Home
        </Link>
        <span>/</span>
        <span className="uppercase text-ink font-semibold">Store Catalog</span>
      </nav>

      {/* Catalog Title Header */}
      <div className="mb-8 border-b-2 border-ink pb-6 flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <span className="type-label text-xs uppercase tracking-widest text-ink-soft block">
            {heading}
          </span>
          <h1 className="type-display text-3xl text-ink sm:text-4xl font-semibold mt-1">
            {displayTitle}
          </h1>
        </div>
        <div className="text-xs text-ink-soft tabular-nums">
          Showing <span className="font-semibold text-ink">{filteredProducts.length}</span> items
        </div>
      </div>

      {/* Catalog Grid with Filters & Search */}
      <CatalogClient
        key={`${initialAudience}-${initialDepartment}-${initialSubcategory}-${initialSearch}-${initialSort}`}
        initialProducts={allProducts}
        initialAudience={initialAudience}
        initialDepartment={initialDepartment}
        initialSubcategory={initialSubcategory}
        initialSearch={initialSearch}
        initialSort={initialSort}
      />
    </div>
  );
}
