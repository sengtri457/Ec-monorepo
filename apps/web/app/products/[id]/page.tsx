import { cache } from "react";
import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { notFound, permanentRedirect } from "next/navigation";
import { fetchProductDetail } from "@/lib/api";
import AddToCartButton from "@/components/AddToCartButton";
import JsonLd from "@/components/JsonLd";
import {
  absoluteUrl,
  buildBreadcrumbJsonLd,
  buildProductJsonLd,
  getProductPath,
  NO_INDEX_METADATA,
  SITE_NAME,
} from "@/lib/seo";

export const revalidate = 60;

const getCachedProduct = cache((id: string) => fetchProductDetail(id));

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  const product = await getCachedProduct(id);

  if (!product) {
    return {
      title: "Product Not Found",
      ...NO_INDEX_METADATA,
    };
  }

  const canonicalPath = getProductPath(product);
  const priceFormatted = Number(product.price).toFixed(2);
  const description = (
    product.description?.trim() ||
    `${product.title} - ${product.category || "Apparel"}${product.fabric ? ` in ${product.fabric}` : ""}. $${priceFormatted} USD with express Cambodia delivery.`
  ).slice(0, 160);
  const ogImageUrl = absoluteUrl(`${canonicalPath}/opengraph-image`);
  const inStock = (product.stock ?? 0) > 0;

  return {
    title: product.title,
    description,
    alternates: {
      canonical: canonicalPath,
    },
    openGraph: {
      type: "website",
      locale: "en_US",
      url: canonicalPath,
      siteName: SITE_NAME,
      title: `${product.title} - $${priceFormatted} USD | ${SITE_NAME}`,
      description,
      images: [
        {
          url: ogImageUrl,
          width: 1200,
          height: 630,
          type: "image/png",
          alt: product.title,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: `${product.title} - $${priceFormatted} USD`,
      description,
      images: [
        {
          url: ogImageUrl,
          alt: product.title,
        },
      ],
    },
    other: {
      "product:price:amount": priceFormatted,
      "product:price:currency": "USD",
      "product:availability": inStock ? "instock" : "oos",
      "product:brand": SITE_NAME,
    },
  };
}

export default async function ProductPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const product = await getCachedProduct(id);

  if (!product) {
    notFound();
  }

  if (/^\d+$/.test(id) && product.slug && product.slug !== id) {
    permanentRedirect(getProductPath(product));
  }

  const canonicalPath = getProductPath(product);
  const breadcrumbs: Array<{ name: string; path: string }> = [
    { name: "Home", path: "/" },
    { name: "Catalog", path: "/catalog" },
  ];
  if (product.audience && product.audience !== "all") {
    breadcrumbs.push({
      name: product.audience.charAt(0).toUpperCase() + product.audience.slice(1),
      path: `/catalog?audience=${encodeURIComponent(product.audience)}`,
    });
  }
  if (product.department && product.department !== "all") {
    breadcrumbs.push({
      name: product.department.charAt(0).toUpperCase() + product.department.slice(1),
      path: `/catalog?dept=${encodeURIComponent(product.department)}`,
    });
  }
  breadcrumbs.push({ name: product.title, path: canonicalPath });

  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8 bg-backdrop text-ink">
      <JsonLd data={buildProductJsonLd(product)} />
      <JsonLd data={buildBreadcrumbJsonLd(breadcrumbs)} />
      {/* Editorial Breadcrumb */}
      <nav aria-label="Breadcrumb" className="mb-8 flex flex-wrap items-center gap-2 text-xs text-ink-soft">
        {breadcrumbs.map((crumb, idx) => {
          const isLast = idx === breadcrumbs.length - 1;
          return (
            <span key={crumb.path} className="inline-flex items-center gap-2">
              {idx > 0 && <span aria-hidden="true">/</span>}
              {isLast ? (
                <span className="font-medium text-ink truncate max-w-xs">
                  {crumb.name}
                </span>
              ) : (
                <Link
                  href={crumb.path}
                  className="hover:text-ink transition-colors underline underline-offset-4 decoration-terracotta/50"
                >
                  {crumb.name}
                </Link>
              )}
            </span>
          );
        })}
      </nav>

      <div className="grid grid-cols-1 gap-12 lg:grid-cols-12">
        {/* Product Media Column */}
        <div className="lg:col-span-7 flex justify-center">
          <div className="relative aspect-square w-full max-h-[520px] overflow-hidden border border-border bg-paper p-6 sm:p-12 shadow-sm flex items-center justify-center">
            <Image
              src={product.thumbnail}
              alt={product.title}
              fill
              sizes="(max-width: 1024px) 100vw, 50vw"
              className="object-contain p-6"
              priority
            />

            {/* Category Pill */}
            <div className="absolute top-4 left-4">
              <span className="border border-border-strong bg-paper px-2.5 py-1 text-xs font-medium text-ink shadow-sm capitalize">
                {product.category}
              </span>
            </div>
          </div>
        </div>

        {/* Product Info & Purchase Column */}
        <div className="lg:col-span-5 flex flex-col justify-between">
          <div>
            {/* Header info */}
            <div className="flex items-center justify-between text-xs text-ink-soft">
              <span className="uppercase tracking-widest font-medium text-[11px] text-ink-soft">
                {product.category || "Apparel"}
              </span>
              <span className="text-forest font-semibold text-[11px] flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-forest" />
                <span>Bakong KHQR &amp; COD Supported</span>
              </span>
            </div>

            <h1 className="type-display mt-3 text-2xl sm:text-3xl lg:text-4xl text-ink font-bold tracking-tight">
              {product.title}
            </h1>

            {/* Price */}
            <div className="mt-4 flex items-baseline gap-3">
              <span className="font-heading text-3xl font-bold tabular-nums text-ink">
                ${product.price.toFixed(2)} USD
              </span>
              <span className="text-xs text-ink-soft">
                VAT included in listed price
              </span>
            </div>

            {/* Description */}
            <div className="mt-6 border-t border-border pt-6">
              <h2 className="text-xs font-semibold tracking-wider uppercase text-ink-soft">
                Design &amp; Material Specifications
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-ink-soft">
                {product.description}
              </p>
              {product.fabric && (
                <p className="mt-2 text-xs text-ink font-medium">
                  Fabric: {product.fabric}
                </p>
              )}
            </div>

            {/* Purchase Options */}
            <div className="mt-8 border-t border-border pt-6">
              <AddToCartButton product={product} />
            </div>
          </div>

          {/* Guarantee Badges */}
          <div className="mt-10 border-t border-border pt-6 grid grid-cols-2 gap-4 text-xs text-ink-soft">
            <div className="border border-border bg-paper p-3.5 shadow-xs">
              <p className="font-semibold text-ink">Phnom Penh Express</p>
              <p className="mt-0.5 text-xs text-ink-soft">1–3h in PP · 1–2d Nationwide</p>
            </div>
            <div className="border border-border bg-paper p-3.5 shadow-xs">
              <p className="font-semibold text-ink">Doorstep Size Exchange</p>
              <p className="mt-0.5 text-xs text-ink-soft">Easy rider exchange upon arrival</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
