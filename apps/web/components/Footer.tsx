import Image from "next/image";
import Link from "next/link";
import FooterNewsletter from "@/components/FooterNewsletter";
import ScrollToTopButton from "@/components/ScrollToTopButton";

export default function Footer() {
  return (
    <footer
      className="w-full bg-ink text-paper border-t border-paper/10"
      aria-label="Site Footer"
    >
      {/* ─── TIER 1: BRAND EDITORIAL & PRIVATE CAPSULE SUBSCRIPTION ─── */}
      <div className="mx-auto max-w-7xl px-[clamp(1.25rem,4vw,3.5rem)] py-[clamp(2.5rem,5vw,4.5rem)]">
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:items-start lg:gap-16">
          {/* Brand Manifesto */}
          <div className="lg:col-span-7 flex flex-col gap-5">
            <div className="flex items-center gap-3">
              <div className="relative h-9 w-12 shrink-0">
                <Image
                  src="/images/logoDevs.png"
                  alt="Clothes™ Logo"
                  fill
                  sizes="48px"
                  className="object-contain brightness-0 invert opacity-95"
                />
              </div>
              <span className="type-label text-sm tracking-widest text-paper/85">
                CLOTHES™ CAMBODIA
              </span>
            </div>

            <p className="type-display text-[clamp(2.25rem,5.5vw,4.25rem)] leading-[0.94] text-paper">
              Minimalism
              <br />
              in Everyday Wear<span className="text-terracotta-light">.</span>
            </p>

            <p className="max-w-xl text-sm leading-relaxed text-paper/80 font-sans">
              Accessible conscious luxury crafted for contemporary everyday living. Spun from breathable 280 GSM long-staple organic cotton, natural European flax linen, and structured silhouettes tailored for comfort and durability in Cambodia&apos;s climate.
            </p>
          </div>

          <FooterNewsletter />
        </div>

        {/* Hairline Divider */}
        <div className="my-[clamp(2.5rem,4vw,3.5rem)] h-px w-full bg-paper/10" />

        {/* ─── TIER 2: 4-COLUMN KNOWLEDGE & NAVIGATION DIRECTORY ─── */}
        <nav
          className="grid grid-cols-1 gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-8 font-sans"
          aria-label="Footer Navigation Directory"
        >
          {/* Column 1: Wardrobe Catalog */}
          <div className="flex flex-col gap-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-widest text-paper/75">
              01 / Wardrobe Catalog
            </p>
            <ul className="flex flex-col gap-2.5 text-xs">
              <li>
                <Link
                  href="/catalog?audience=men"
                  className="text-paper/80 hover:text-paper hover:translate-x-0.5 inline-flex transition-all"
                >
                  Men&apos;s Collection
                </Link>
              </li>
              <li>
                <Link
                  href="/catalog?audience=women"
                  className="text-paper/80 hover:text-paper hover:translate-x-0.5 inline-flex transition-all"
                >
                  Women&apos;s Collection
                </Link>
              </li>
              <li>
                <Link
                  href="/catalog?audience=unisex"
                  className="text-paper/80 hover:text-paper hover:translate-x-0.5 inline-flex transition-all"
                >
                  Modern Unisex
                </Link>
              </li>
              <li>
                <Link
                  href="/catalog?dept=shoes"
                  className="text-paper/80 hover:text-paper hover:translate-x-0.5 inline-flex transition-all"
                >
                  Curated Footwear
                </Link>
              </li>
              <li>
                <Link
                  href="/catalog?dept=accessories"
                  className="text-paper/80 hover:text-paper hover:translate-x-0.5 inline-flex transition-all"
                >
                  Capsule Accessories
                </Link>
              </li>
              <li>
                <Link
                  href="/#pieces"
                  className="text-terracotta-light font-medium hover:underline inline-flex items-center gap-1 transition-all"
                >
                  Curated Capsule Lookbook ↑
                </Link>
              </li>
            </ul>
          </div>

          {/* Column 2: Cambodia Delivery & Client Concierge */}
          <div className="flex flex-col gap-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-widest text-paper/75">
              02 / Delivery &amp; Concierge
            </p>
            <ul className="flex flex-col gap-2.5 text-xs">
              <li>
                <Link
                  href="/cart"
                  className="text-paper/80 hover:text-paper hover:translate-x-0.5 inline-flex transition-all"
                >
                  Shopping Bag
                </Link>
              </li>
              <li>
                <Link
                  href="/profile"
                  className="text-paper/80 hover:text-paper hover:translate-x-0.5 inline-flex transition-all"
                >
                  Customer Account &amp; Order Status
                </Link>
              </li>
              <li>
                <Link
                  href="/tracking"
                  className="text-terracotta-light font-medium hover:text-paper hover:translate-x-0.5 inline-flex items-center gap-1.5 transition-all"
                >
                  <span>Track Your Delivery (Live GPS)</span>
                  <span aria-hidden="true">&rarr;</span>
                </Link>
              </li>
              <li className="text-paper/80">
                <span className="text-paper/90 font-medium">
                  Phnom Penh Express Delivery
                </span>
                <span className="block text-[11px] text-paper/75">
                  Same-Day Rider &amp; Next-Day Doorstep
                </span>
              </li>
              <li className="text-paper/80">
                <span className="text-paper/90 font-medium">
                  24 Provincial Delivery
                </span>
                <span className="block text-[11px] text-paper/75">
                  Siem Reap, Battambang, Sihanoukville &amp; more
                </span>
              </li>
              <li className="pt-1 border-t border-paper/10 text-paper/75 text-[11px]">
                <div className="text-paper/90 flex items-center gap-1.5">
                  <span className="text-sky-300" aria-hidden="true">
                    ●
                  </span>
                  <span>Telegram Concierge:</span>
                  <a
                    href="https://t.me/clothesconcierge"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-terracotta-light underline hover:text-paper transition-colors"
                  >
                    @clothesconcierge
                  </a>
                </div>
                <a
                  href="tel:+85512345678"
                  className="hover:text-terracotta-light transition-colors block mt-1 text-paper/85"
                >
                  Hotline: +855 (0) 12 345 678
                </a>
                <a
                  href="mailto:concierge@clothesbrand.com"
                  className="hover:text-terracotta-light transition-colors block mt-0.5 text-paper/75"
                >
                  concierge@clothesbrand.com
                </a>
              </li>
            </ul>
          </div>

          {/* Column 3: Phnom Penh Studio & Flagship */}
          <div className="flex flex-col gap-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-widest text-paper/75">
              03 / Studio &amp; Showroom
            </p>
            <div className="flex flex-col gap-3 text-xs text-paper/80">
              <div>
                <p className="font-medium text-paper">
                  Phnom Penh Flagship Studio
                </p>
                <p className="mt-0.5 text-[11px] text-paper/75 leading-relaxed">
                  Boeng Keng Kang 1 (BKK1)
                  <br />
                  Phnom Penh, Kingdom of Cambodia
                </p>
              </div>

              <div>
                <p className="font-medium text-paper">
                  Opening &amp; Fitting Hours
                </p>
                <p className="mt-0.5 text-[11px] text-paper/75 leading-relaxed">
                  Mon – Sat: 9:00 AM – 8:00 PM
                  <br />
                  Sunday: 10:00 AM – 6:00 PM
                </p>
              </div>

              <div className="pt-1.5 border-t border-paper/10 text-[11px] text-paper/75 flex flex-col gap-1">
                <Link
                  href="/about"
                  className="text-paper/85 hover:text-paper underline underline-offset-4"
                >
                  About Our Phnom Penh Studio
                </Link>
                <Link
                  href="/shipping-returns"
                  className="text-terracotta-light hover:text-paper underline underline-offset-4"
                >
                  Shipping &amp; 30-Day Size Exchanges
                </Link>
              </div>
            </div>
          </div>

          {/* Column 4: Local Payment & Conscious Standard */}
          <div className="flex flex-col gap-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-widest text-paper/75">
              04 / Payment &amp; Standards
            </p>
            <div className="flex flex-col gap-2.5 text-xs text-paper/80">
              <div className="rounded border border-paper/15 bg-paper/[0.02] p-3 space-y-1">
                <div className="flex items-center gap-1.5">
                  <span className="rounded-xs bg-terracotta-dark px-1.5 py-0.5 text-[9px] font-bold text-paper">
                    KHQR
                  </span>
                  <p className="font-semibold text-paper text-[11px] uppercase tracking-wider">
                    Bakong Instant Scan
                  </p>
                </div>
                <p className="text-[11px] text-paper/75 leading-relaxed">
                  ABA Mobile, Wing, ACLEDA, or any Bakong bank app. Zero processing fees.
                </p>
              </div>

              <div className="rounded border border-paper/15 bg-paper/[0.02] p-3 space-y-1">
                <p className="font-semibold text-paper text-[11px] uppercase tracking-wider">
                  Cash On Delivery (COD)
                </p>
                <p className="text-[11px] text-paper/75 leading-relaxed">
                  Inspect parcel at doorstep before paying delivery rider in USD or KHR.
                </p>
              </div>
            </div>
          </div>
        </nav>

        {/* Hairline Divider */}
        <div className="my-[clamp(2rem,3.5vw,3rem)] h-px w-full bg-paper/10" />

        {/* ─── TIER 3: LEGAL, ACCEPTED LOCAL PAYMENTS & UTILITY ─── */}
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between text-xs text-paper/75 font-sans">
          {/* Copyright & Local Hub Attribution */}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <p className="text-paper/85 text-[11px]">
              © {new Date().getFullYear()} Clothes™ Cambodia. All Rights Reserved.
            </p>
            <span className="hidden sm:inline text-paper/75" aria-hidden="true">
              •
            </span>
            <span className="text-[11px] text-paper/75">
              BKK1, Phnom Penh | Nationwide Cambodia Delivery
            </span>
            <span className="hidden sm:inline text-paper/75" aria-hidden="true">
              •
            </span>
            <Link
              href="/privacy"
              className="text-[11px] text-paper/80 hover:text-paper underline underline-offset-4"
            >
              Privacy Policy
            </Link>
            <Link
              href="/terms"
              className="text-[11px] text-paper/80 hover:text-paper underline underline-offset-4"
            >
              Terms of Service
            </Link>
          </div>

          {/* Localized Payment Methods Badges */}
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[10px] font-semibold text-paper/75 uppercase tracking-widest mr-1">
              Payment:
            </span>
            <span className="inline-flex items-center justify-center rounded border border-terracotta-light/40 bg-terracotta-light/10 px-2 py-1 text-[10px] font-semibold tracking-wider text-terracotta-light">
              KHQR
            </span>
            <span className="inline-flex items-center justify-center rounded border border-paper/20 bg-paper/5 px-2 py-1 text-[10px] font-semibold tracking-wider text-paper/85">
              ABA BANK
            </span>
            <span className="inline-flex items-center justify-center rounded border border-paper/20 bg-paper/5 px-2 py-1 text-[10px] font-semibold tracking-wider text-paper/85">
              WING
            </span>
            <span className="inline-flex items-center justify-center rounded border border-paper/20 bg-paper/5 px-2 py-1 text-[10px] font-semibold tracking-wider text-paper/85">
              ACLEDA
            </span>
            <span className="inline-flex items-center justify-center rounded border border-paper/20 bg-paper/5 px-2 py-1 text-[10px] font-semibold tracking-wider text-paper/85">
              COD ($ / ៛)
            </span>
          </div>

          {/* Smooth Scroll Back to Top Action */}
          <div className="flex items-center justify-between sm:justify-end gap-6 pt-2 lg:pt-0 border-t border-paper/10 lg:border-t-0">
            <ScrollToTopButton />
          </div>
        </div>
      </div>
    </footer>
  );
}
