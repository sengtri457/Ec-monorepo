import type { Metadata } from "next";
import Link from "next/link";
import JsonLd from "@/components/JsonLd";
import { buildBreadcrumbJsonLd, SITE_NAME } from "@/lib/seo";

const PAGE_TITLE = "Shipping, Payments & Size Exchanges";
const PAGE_DESCRIPTION =
  "Phnom Penh Express 1-3h rider delivery, 24-province Cambodia shipping, Bakong KHQR and Cash on Delivery details, and 30-day doorstep size exchanges.";

export const metadata: Metadata = {
  title: PAGE_TITLE,
  description: PAGE_DESCRIPTION,
  alternates: {
    canonical: "/shipping-returns",
  },
  openGraph: {
    type: "website",
    locale: "en_US",
    url: "/shipping-returns",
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

export default function ShippingReturnsPage() {
  const breadcrumbs = [
    { name: "Home", path: "/" },
    { name: "Shipping & Returns", path: "/shipping-returns" },
  ];

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8 text-ink">
      <JsonLd data={buildBreadcrumbJsonLd(breadcrumbs)} />

      <nav aria-label="Breadcrumb" className="mb-8 flex items-center gap-2 text-xs text-ink-soft">
        <Link href="/" className="hover:text-ink underline underline-offset-4 decoration-terracotta/50">
          Home
        </Link>
        <span aria-hidden="true">/</span>
        <span className="font-semibold text-ink">Shipping &amp; Returns</span>
      </nav>

      <header className="border-b-2 border-ink pb-6">
        <span className="type-label text-xs uppercase tracking-widest text-terracotta block">
          Delivery &amp; Client Care
        </span>
        <h1 className="type-display mt-2 text-3xl sm:text-4xl font-semibold text-ink">
          Shipping, Payments &amp; 30-Day Exchanges
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-soft max-w-2xl">
          Clear delivery windows across Phnom Penh and all 24 provinces, instant Bakong KHQR or doorstep Cash on Delivery, and straightforward size exchanges.
        </p>
      </header>

      <div className="mt-10 space-y-6">
        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            1. Cambodia Delivery Windows
          </h2>
          <ul className="mt-3 space-y-2 text-xs leading-relaxed text-ink-soft list-disc pl-4">
            <li>
              <strong className="text-ink">Phnom Penh Express:</strong> 1 to 3 hours via dedicated local rider with live GPS tracking.
            </li>
            <li>
              <strong className="text-ink">Phnom Penh Standard:</strong> Same-day or next-day scheduled doorstep handoff.
            </li>
            <li>
              <strong className="text-ink">Provincial Delivery:</strong> 24 to 48 hours to Siem Reap, Battambang, Sihanoukville, Kampot, and nationwide hubs.
            </li>
          </ul>
        </section>

        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            2. Accepted Payment Methods
          </h2>
          <ul className="mt-3 space-y-2 text-xs leading-relaxed text-ink-soft list-disc pl-4">
            <li>
              <strong className="text-ink">Bakong KHQR:</strong> Scan dynamically generated EMVCo QR codes from ABA Mobile, Wing, ACLEDA, or any Bakong-supported banking app with zero processing surcharge.
            </li>
            <li>
              <strong className="text-ink">Cash on Delivery (COD):</strong> Inspect your parcel at the doorstep before settling in USD or KHR.
            </li>
          </ul>
        </section>

        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            3. 30-Day Doorstep Size Exchanges
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            Unworn garments with original tags attached qualify for size exchange within 30 days of delivery. Contact our concierge on Telegram (@clothesconcierge) or email concierge@clothesbrand.com with your order number to arrange a rider swap or BKK1 studio fitting.
          </p>
        </section>
      </div>
    </div>
  );
}
