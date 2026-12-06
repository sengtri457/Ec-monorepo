import type { Metadata } from "next";
import Link from "next/link";
import JsonLd from "@/components/JsonLd";
import { buildBreadcrumbJsonLd, SITE_NAME } from "@/lib/seo";

const PAGE_TITLE = "Privacy Policy";
const PAGE_DESCRIPTION =
  "How Clothes™ Cambodia handles customer contact information, delivery addresses, order tracking tokens, and browser storage.";

export const metadata: Metadata = {
  title: PAGE_TITLE,
  description: PAGE_DESCRIPTION,
  alternates: {
    canonical: "/privacy",
  },
  openGraph: {
    type: "website",
    locale: "en_US",
    url: "/privacy",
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

export default function PrivacyPage() {
  const breadcrumbs = [
    { name: "Home", path: "/" },
    { name: "Privacy Policy", path: "/privacy" },
  ];

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8 text-ink">
      <JsonLd data={buildBreadcrumbJsonLd(breadcrumbs)} />

      <nav aria-label="Breadcrumb" className="mb-8 flex items-center gap-2 text-xs text-ink-soft">
        <Link href="/" className="hover:text-ink underline underline-offset-4 decoration-terracotta/50">
          Home
        </Link>
        <span aria-hidden="true">/</span>
        <span className="font-semibold text-ink">Privacy Policy</span>
      </nav>

      <header className="border-b-2 border-ink pb-6">
        <span className="type-label text-xs uppercase tracking-widest text-terracotta block">
          Client Privacy
        </span>
        <h1 className="type-display mt-2 text-3xl sm:text-4xl font-semibold text-ink">
          Privacy Policy
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-soft max-w-2xl">
          Clothes™ collects only the information needed to fulfill orders, verify Bakong KHQR payments, and coordinate local Cambodia deliveries.
        </p>
      </header>

      <div className="mt-10 space-y-6">
        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            1. Information We Collect
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            When you place an order or create an account, we store your name, email address, phone number, optional Telegram handle, and Cambodia shipping address (city/province, khan/district, sangkat, street address, and landmark) solely to dispatch and confirm your order.
          </p>
        </section>

        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            2. Order Security &amp; Local Storage
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            Guest invoices and payment status checks are protected by per-order access tokens. Your shopping bag and wishlist preferences are stored locally in your browser so you can review saved items across visits.
          </p>
        </section>

        <section className="border border-border bg-paper p-6 shadow-xs">
          <h2 className="type-display text-lg font-semibold text-ink">
            3. Contact &amp; Data Requests
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-ink-soft">
            To update or request deletion of your customer profile or saved addresses, email{" "}
            <a
              href="mailto:concierge@clothesbrand.com"
              className="text-ink underline underline-offset-4 hover:text-terracotta"
            >
              concierge@clothesbrand.com
            </a>{" "}
            or message @clothesconcierge on Telegram.
          </p>
        </section>
      </div>
    </div>
  );
}
