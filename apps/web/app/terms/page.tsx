import type { Metadata } from "next";
import Link from "next/link";
import JsonLd from "@/components/JsonLd";
import { buildBreadcrumbJsonLd, SITE_NAME } from "@/lib/seo";

const PAGE_TITLE = "Terms of Service";
const PAGE_DESCRIPTION =
  "Terms governing purchases, USD and KHR pricing, 15-minute stock reservations, Bakong KHQR settlement, and size exchanges at Clothes™ Cambodia.";

export const metadata: Metadata = {
  title: PAGE_TITLE,
  description: PAGE_DESCRIPTION,
  alternates: {
    canonical: "/terms",
  },
  openGraph: {
    type: "website",
    locale: "en_US",
    url: "/terms",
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

export default function TermsPage() {
  const breadcrumbs = [
    { name: "Home", path: "/" },
    { name: "Terms of Service", path: "/terms" },
  ];

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8 text-ink">
      <JsonLd data={buildBreadcrumbJsonLd(breadcrumbs)} />

      <nav aria-label="Breadcrumb" className="mb-8 flex items-center gap-2 text-xs text-ink-soft">
        <Link href="/" className="hover:text-ink underline underline-offset-4 decoration-terracotta/50">
          Home
        </Link>
        <span aria-hidden="true">/</span>
        <span className="font-semibold text-ink">Terms of Service</span>
      </nav>

      <header className="border-b-2 border-ink pb-6">
        <span className="type-label text-xs uppercase tracking-widest text-terracotta block">
          Store Terms
        </span>
        <h1 className="type-display mt-2 text-3xl sm:text-4xl font-semibold text-ink">
          Terms of Service
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-soft max-w-2xl">
          These terms apply to all online and BKK1 studio orders placed through Clothes™ Cambodia.
        </p>
      </header>

      <div className="mt-10 space-y-6">
        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            1. Pricing &amp; Currency
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            All catalog prices are displayed in US Dollars (USD). When paying via Bakong KHQR or Cash on Delivery in Cambodian Riel (KHR), totals are calculated using the standard checkout conversion rate shown on your invoice.
          </p>
        </section>

        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            2. Stock Reservations &amp; KHQR Expiry
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            Inventory is reserved at checkout and dynamic Bakong KHQR codes remain active for 15 minutes. Unpaid expired QR codes may be refreshed directly from the checkout payment dialog while inventory remains available.
          </p>
        </section>

        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            3. Fulfillment &amp; Exchanges
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            Dispatch times depend on accurate recipient contact numbers and Cambodia delivery coordinates. Eligible unworn items may be exchanged within 30 days under our{" "}
            <Link href="/shipping-returns" className="text-ink underline underline-offset-4 hover:text-terracotta">
              Shipping &amp; Returns Policy
            </Link>
            .
          </p>
        </section>
      </div>
    </div>
  );
}
