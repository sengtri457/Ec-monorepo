"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { buildCatalogHref } from "@/lib/catalog-links";

interface HeaderMobileDrawerProps {
  wishlistCount: number;
  isWishlistLoaded: boolean;
  onClose: () => void;
  onCloseAll: () => void;
  onOpenWishlist: () => void;
}

/**
 * Mobile off-canvas navigation drawer loaded lazily when hamburger button is tapped.
 */
export default function HeaderMobileDrawer({
  wishlistCount,
  isWishlistLoaded,
  onClose,
  onCloseAll,
  onOpenWishlist,
}: HeaderMobileDrawerProps) {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState("");
  const [mobileAccordion, setMobileAccordion] = useState<string | null>("men");

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    const href = buildCatalogHref({ search: searchQuery.trim() });
    onCloseAll();
    setSearchQuery("");
    router.push(href);
  };

  return (
    <div className="fixed inset-0 z-50 lg:hidden">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-ink/50 backdrop-blur-sm transition-opacity"
        onClick={onClose}
      />

      {/* Off-Canvas Slide Panel */}
      <div
        id="mobile-navigation"
        role="dialog"
        aria-modal="true"
        aria-label="Navigation Menu"
        className="fixed inset-y-0 left-0 h-[100dvh] w-full max-w-xs bg-paper shadow-2xl flex flex-col z-10 border-r border-border"
      >
        {/* Drawer Top */}
        <div className="flex items-center justify-between p-4 border-b border-border bg-canvas/40">
          <div className="flex items-center gap-2">
            <div className="relative h-6 w-8">
              <Image
                src="/images/logoDevs.png"
                alt="Clothes Logo"
                fill
                sizes="32px"
                className="object-contain"
              />
            </div>
            <span className="type-display text-lg font-semibold text-ink">
              Clothes™
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Navigation Menu"
            className="min-h-[44px] min-w-[44px] flex items-center justify-center p-2 text-ink-soft hover:text-ink text-base cursor-pointer"
          >
            ✕
          </button>
        </div>

        {/* Drawer Search */}
        <div className="p-4 border-b border-border">
          <form
            onSubmit={handleSearchSubmit}
            className="flex items-center border border-border bg-canvas/30 rounded px-3 py-1.5"
          >
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search catalog..."
              aria-label="Search mobile catalog"
              className="w-full text-xs text-ink placeholder:text-placeholder focus:outline-none bg-transparent"
            />
            <button
              type="submit"
              aria-label="Submit catalog search"
              className="text-xs font-sans text-ink-soft"
            >
              ↵
            </button>
          </form>
        </div>

        {/* Drawer Navigation Links */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {/* Wishlist Link in Mobile Drawer */}
          <button
            type="button"
            onClick={() => {
              onClose();
              onOpenWishlist();
            }}
            className="flex items-center justify-between w-full py-2 text-xs font-semibold uppercase tracking-wider text-ink border-b border-border cursor-pointer text-left"
          >
            <span className="flex items-center gap-2">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                className={`h-4 w-4 shrink-0 transition-colors ${
                  wishlistCount > 0 ? "fill-ctrl-red text-ctrl-red" : "fill-none text-ink"
                }`}
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z"
                />
              </svg>
              Saved Pieces / Wishlist
            </span>
            {isWishlistLoaded && wishlistCount > 0 ? (
              <span className="flex h-4 min-w-4 shrink-0 items-center justify-center rounded-full bg-ctrl-red px-1.5 text-[10px] font-bold text-paper tabular-nums">
                {wishlistCount}
              </span>
            ) : (
              <span className="text-[10px] text-ink-soft">0</span>
            )}
          </button>

          {/* 1. New In */}
          <Link
            href="/#pieces"
            onClick={onClose}
            className="flex items-center justify-between py-2 text-xs font-semibold uppercase tracking-wider text-ink border-b border-border"
          >
            <span className="flex items-center gap-2">
              <span className="h-1.5 w-1.5 rounded-full bg-ctrl-red" />
              Autumn Capsule
            </span>
            <span className="text-[10px] text-terracotta-dark font-semibold">
              NEW
            </span>
          </Link>

          {/* 2. Men Accordion */}
          <div className="border-b border-border pb-3">
            <button
              type="button"
              onClick={() =>
                setMobileAccordion(mobileAccordion === "men" ? null : "men")
              }
              className="flex w-full items-center justify-between py-2 text-xs font-semibold uppercase tracking-wider text-ink"
            >
              <span>Men</span>
              <span className="text-xs">
                {mobileAccordion === "men" ? "−" : "+"}
              </span>
            </button>
            {mobileAccordion === "men" && (
              <div className="pl-3 pt-2 space-y-2 text-xs text-ink-soft">
                <Link
                  href={buildCatalogHref({
                    audience: "men",
                    subcategory: "tshirt",
                  })}
                  onClick={onCloseAll}
                  className="block text-left py-1 hover:text-ink"
                >
                  Long-Staple Tees
                </Link>
                <Link
                  href={buildCatalogHref({
                    audience: "men",
                    subcategory: "sweater",
                  })}
                  onClick={onCloseAll}
                  className="block text-left py-1 hover:text-ink"
                >
                  Thermal Sweaters &amp; Knits
                </Link>
                <Link
                  href={buildCatalogHref({
                    audience: "men",
                    subcategory: "hoodies",
                  })}
                  onClick={onCloseAll}
                  className="block text-left py-1 hover:text-ink"
                >
                  French Terry Hoodies
                </Link>
                <Link
                  href={buildCatalogHref({ audience: "men" })}
                  onClick={onCloseAll}
                  className="block text-left py-1 font-semibold text-terracotta-dark"
                >
                  All Men&apos;s Silhouettes &rarr;
                </Link>
              </div>
            )}
          </div>

          {/* 3. Women Accordion */}
          <div className="border-b border-border pb-3">
            <button
              type="button"
              onClick={() =>
                setMobileAccordion(mobileAccordion === "women" ? null : "women")
              }
              className="flex w-full items-center justify-between py-2 text-xs font-semibold uppercase tracking-wider text-ink"
            >
              <span>Women</span>
              <span className="text-xs">
                {mobileAccordion === "women" ? "−" : "+"}
              </span>
            </button>
            {mobileAccordion === "women" && (
              <div className="pl-3 pt-2 space-y-2 text-xs text-ink-soft">
                <Link
                  href={buildCatalogHref({
                    audience: "women",
                    subcategory: "tshirt",
                  })}
                  onClick={onCloseAll}
                  className="block text-left py-1 hover:text-ink"
                >
                  Organic Cotton Tops
                </Link>
                <Link
                  href={buildCatalogHref({
                    audience: "women",
                    subcategory: "sweater",
                  })}
                  onClick={onCloseAll}
                  className="block text-left py-1 hover:text-ink"
                >
                  Fine-Knit Sweaters
                </Link>
                <Link
                  href={buildCatalogHref({ audience: "women" })}
                  onClick={onCloseAll}
                  className="block text-left py-1 font-semibold text-terracotta-dark"
                >
                  All Women&apos;s Silhouettes &rarr;
                </Link>
              </div>
            )}
          </div>

          {/* 4. Footwear Accordion */}
          <div className="border-b border-border pb-3">
            <button
              type="button"
              onClick={() =>
                setMobileAccordion(mobileAccordion === "shoes" ? null : "shoes")
              }
              className="flex w-full items-center justify-between py-2 text-xs font-semibold uppercase tracking-wider text-ink"
            >
              <span>Footwear</span>
              <span className="text-xs">
                {mobileAccordion === "shoes" ? "−" : "+"}
              </span>
            </button>
            {mobileAccordion === "shoes" && (
              <div className="pl-3 pt-2 space-y-2 text-xs text-ink-soft">
                <Link
                  href={buildCatalogHref({
                    dept: "shoes",
                    subcategory: "lifestyle",
                  })}
                  onClick={onCloseAll}
                  className="block text-left py-1 hover:text-ink"
                >
                  Lifestyle Classics
                </Link>
                <Link
                  href={buildCatalogHref({
                    dept: "shoes",
                    subcategory: "running",
                  })}
                  onClick={onCloseAll}
                  className="block text-left py-1 hover:text-ink"
                >
                  Vintage Runners
                </Link>
                <Link
                  href={buildCatalogHref({ dept: "shoes" })}
                  onClick={onCloseAll}
                  className="block text-left py-1 font-semibold text-terracotta-dark"
                >
                  All Footwear &rarr;
                </Link>
              </div>
            )}
          </div>

          {/* 5. Editorial & Archive */}
          <Link
            href="/#pieces"
            onClick={onCloseAll}
            className="block py-2 text-xs font-semibold uppercase tracking-wider text-ink"
          >
            Editorial Lookbook
          </Link>
          <Link
            href={buildCatalogHref({ sort: "price-asc" })}
            onClick={onCloseAll}
            className="flex items-center justify-between w-full py-2 text-xs font-semibold uppercase tracking-wider text-ink"
          >
            <span>Archive Clearance</span>
            <span className="rounded bg-terracotta/10 px-1.5 py-0.5 text-[9px] font-semibold text-terracotta-dark">
              -30%
            </span>
          </Link>
        </div>

        {/* Drawer Bottom */}
        <div className="p-4 border-t border-border bg-canvas/40 space-y-2 text-[11px] font-sans text-ink-soft">
          <div className="flex items-center justify-between">
            <span>Currency:</span>
            <span className="font-semibold text-ink">USD ($)</span>
          </div>
          <div>
            <span>Concierge: concierge@clothesbrand.com</span>
          </div>
        </div>
      </div>
    </div>
  );
}
