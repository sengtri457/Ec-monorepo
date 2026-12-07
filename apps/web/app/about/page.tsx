import type { Metadata } from "next";
import Link from "next/link";
import JsonLd from "@/components/JsonLd";
import { buildBreadcrumbJsonLd, SITE_NAME } from "@/lib/seo";

const PAGE_TITLE = "About Clothes™ Cambodia";
const PAGE_DESCRIPTION =
  "Learn about Clothes™ Cambodia: tactile sustainable fabrics tailored for tropical weather, our BKK1 Phnom Penh studio, and conscious everyday essentials.";

export const metadata: Metadata = {
  title: PAGE_TITLE,
  description: PAGE_DESCRIPTION,
  alternates: {
    canonical: "/about",
  },
  openGraph: {
    type: "website",
    locale: "en_US",
    url: "/about",
    siteName: SITE_NAME,
    title: `${PAGE_TITLE} | ${SITE_NAME}`,
    description: PAGE_DESCRIPTION,
    images: [
      {
        url: "/opengraph-image",
        width: 1200,
        height: 630,
        type: "image/png",
        alt: `${PAGE_TITLE} - ${SITE_NAME}`,
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: `${PAGE_TITLE} | ${SITE_NAME}`,
    description: PAGE_DESCRIPTION,
    images: [
      {
        url: "/opengraph-image",
        alt: `${PAGE_TITLE} - ${SITE_NAME}`,
      },
    ],
  },
};

export default function AboutPage() {
  const breadcrumbs = [
    { name: "Home", path: "/" },
    { name: "About", path: "/about" },
  ];

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8 text-ink">
      <JsonLd data={buildBreadcrumbJsonLd(breadcrumbs)} />

      <nav aria-label="Breadcrumb" className="mb-8 flex items-center gap-2 text-xs text-ink-soft">
        <Link href="/" className="hover:text-ink underline underline-offset-4 decoration-terracotta/50">
          Home
        </Link>
        <span aria-hidden="true">/</span>
        <span className="font-semibold text-ink">About</span>
      </nav>

      <header className="border-b-2 border-ink pb-6">
        <span className="type-label text-xs uppercase tracking-widest text-terracotta block">
          Our Story &amp; Studio
        </span>
        <h1 className="type-display mt-2 text-3xl sm:text-4xl font-semibold text-ink">
          Accessible Conscious Luxury in Phnom Penh
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-soft max-w-2xl">
          Clothes™ designs and curates versatile wardrobe essentials built for Cambodia&apos;s climate: breathable natural fabrics, clean silhouettes, and transparent service from studio to doorstep.
        </p>
      </header>

      <div className="mt-10 grid grid-cols-1 gap-6 sm:grid-cols-2">
        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            Material Discipline
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            Every capsule prioritizes tactile durability and airflow, pairing pre-shrunk organic cotton, stone-washed European flax linen, and soft-washed selvedge denim selected to stay crisp outdoors and indoors.
          </p>
        </section>

        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            BKK1 Flagship Studio
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            Boeng Keng Kang 1 (BKK1), Phnom Penh, Kingdom of Cambodia.
          </p>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            Fitting Hours: Monday to Saturday 9:00 AM to 8:00 PM; Sunday 10:00 AM to 6:00 PM.
          </p>
        </section>
      </div>

      <section className="mt-8 border border-border bg-canvas p-6">
        <h2 className="type-display text-lg font-semibold text-ink">
          Direct Client Concierge
        </h2>
        <p className="mt-2 text-xs leading-relaxed text-ink-soft">
          Reach our Phnom Penh styling and delivery desk directly on Telegram at{" "}
          <a
            href="https://t.me/clothesconcierge"
            target="_blank"
            rel="noopener noreferrer"
            className="text-ink underline underline-offset-4 hover:text-terracotta"
          >
            @clothesconcierge
          </a>
          , by phone at{" "}
          <a href="tel:+85512345678" className="text-ink underline underline-offset-4 hover:text-terracotta">
            +855 (0) 12 345 678
          </a>
          , or via email at{" "}
          <a
            href="mailto:concierge@clothesbrand.com"
            className="text-ink underline underline-offset-4 hover:text-terracotta"
          >
            concierge@clothesbrand.com
          </a>
          .
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link
            href="/catalog"
            className="type-label inline-flex items-center bg-ink px-5 py-2.5 text-xs uppercase tracking-wider text-paper hover:bg-ink-soft transition-colors"
          >
            Browse Full Catalog
          </Link>
          <Link
            href="/shipping-returns"
            className="type-label inline-flex items-center border border-border-strong bg-paper px-5 py-2.5 text-xs uppercase tracking-wider text-ink hover:border-ink transition-colors"
          >
            Shipping &amp; Exchanges
          </Link>
        </div>
      </section>
    </div>
  );
}
