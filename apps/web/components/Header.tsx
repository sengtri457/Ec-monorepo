"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import dynamic from "next/dynamic";
import Image from "next/image";
import Link from "next/link";
import { useCart } from "@/context/CartContext";
import { useAuth } from "@/context/AuthContext";
import { useWishlist } from "@/context/WishlistContext";
import { buildCatalogHref, MegaMenuKey } from "@/lib/catalog-links";

const HeaderSearchOverlay = dynamic(
  () => import("@/components/header/HeaderSearchOverlay"),
  { ssr: false },
);

const HeaderMegaMenu = dynamic(
  () => import("@/components/header/HeaderMegaMenu"),
  { ssr: false },
);

const HeaderMobileDrawer = dynamic(
  () => import("@/components/header/HeaderMobileDrawer"),
  { ssr: false },
);

export default function Header() {
  const { itemCount, isLoaded, openDrawer } = useCart();
  const { user, isLoaded: isAuthLoaded } = useAuth();
  const {
    itemCount: wishlistCount,
    isLoaded: isWishlistLoaded,
    openDrawer: openWishlistDrawer,
  } = useWishlist();

  const [activeMenu, setActiveMenu] = useState<MegaMenuKey>(null);
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  const timeoutRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (
        e.key === "/" &&
        !["INPUT", "TEXTAREA", "SELECT"].includes(
          document.activeElement?.tagName || "",
        )
      ) {
        e.preventDefault();
        setIsSearchOpen(true);
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  useEffect(() => {
    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
    };
  }, []);

  const clearMenuTimeout = useCallback(() => {
    if (timeoutRef.current) clearTimeout(timeoutRef.current);
  }, []);

  const handleMouseEnter = useCallback(
    (key: Exclude<MegaMenuKey, null>) => {
      clearMenuTimeout();
      setActiveMenu(key);
    },
    [clearMenuTimeout],
  );

  const handleMouseLeave = useCallback(() => {
    timeoutRef.current = setTimeout(() => {
      setActiveMenu(null);
    }, 150);
  }, []);

  const closeAllMenus = useCallback(() => {
    setActiveMenu(null);
    setIsMobileMenuOpen(false);
    setIsSearchOpen(false);
  }, []);

  return (
    <header
      className="sticky top-0 z-40 w-full border-b border-border bg-backdrop/95 backdrop-blur-md relative"
      onMouseLeave={handleMouseLeave}
    >
      {isSearchOpen && (
        <HeaderSearchOverlay
          onClose={() => setIsSearchOpen(false)}
          onCloseAll={closeAllMenus}
        />
      )}

      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        {/* Left: Mobile Hamburger & Brand */}
        <div className="flex items-center gap-4 lg:gap-8">
          <button
            type="button"
            onClick={() => setIsMobileMenuOpen(true)}
            aria-label="Open Navigation Menu"
            aria-expanded={isMobileMenuOpen}
            aria-controls="mobile-navigation"
            className="lg:hidden min-h-[44px] min-w-[44px] flex items-center justify-center -ml-2 p-2 text-ink hover:text-ctrl-red transition-colors cursor-pointer"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="h-5 w-5"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={1.8}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M4 6h16M4 12h16M4 18h16"
              />
            </svg>
          </button>

          {/* Brand Logo & Name */}
          <Link
            href="/"
            className="flex items-center gap-2.5 text-ink transition-opacity hover:opacity-85"
          >
            <div className="relative h-7 w-9 shrink-0">
              <Image
                src="/images/logoDevs.png"
                alt="Clothes™ Logo"
                fill
                sizes="36px"
                loading="eager"
                className="object-contain"
              />
            </div>
            <span className="type-display text-2xl font-semibold tracking-tight">
              Clothes
              <span className="text-xs align-super font-sans text-ink-soft">
                ™
              </span>
            </span>
          </Link>

          {/* Desktop Primary Navigation Links */}
          <nav
            aria-label="Primary navigation"
            className="hidden lg:flex items-center gap-1 text-xs font-medium uppercase tracking-wider text-ink-soft"
          >
            <Link
              href="/catalog"
              className="px-3 py-4 transition-colors hover:text-ink font-semibold text-ink"
            >
              Catalog
            </Link>

            <Link
              href="/#pieces"
              className="px-3 py-4 transition-colors hover:text-ink flex items-center gap-1.5 relative group"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-ctrl-red animate-pulse" />
              <span>Capsule</span>
            </Link>

            <div
              className="relative"
              onMouseEnter={() => handleMouseEnter("men")}
            >
              <Link
                href={buildCatalogHref({ audience: "men" })}
                onClick={closeAllMenus}
                className={`px-3 py-4 transition-colors hover:text-ink flex items-center gap-1 cursor-pointer ${
                  activeMenu === "men" ? "text-ink font-semibold" : ""
                }`}
              >
                <span>Men</span>
                <span
                  aria-hidden="true"
                  className={`text-[9px] transition-transform duration-200 ${activeMenu === "men" ? "rotate-180" : ""}`}
                >
                  ▾
                </span>
              </Link>
            </div>

            <div
              className="relative"
              onMouseEnter={() => handleMouseEnter("women")}
            >
              <Link
                href={buildCatalogHref({ audience: "women" })}
                onClick={closeAllMenus}
                className={`px-3 py-4 transition-colors hover:text-ink flex items-center gap-1 cursor-pointer ${
                  activeMenu === "women" ? "text-ink font-semibold" : ""
                }`}
              >
                <span>Women</span>
                <span
                  aria-hidden="true"
                  className={`text-[9px] transition-transform duration-200 ${activeMenu === "women" ? "rotate-180" : ""}`}
                >
                  ▾
                </span>
              </Link>
            </div>

            <div
              className="relative"
              onMouseEnter={() => handleMouseEnter("footwear")}
            >
              <Link
                href={buildCatalogHref({ dept: "shoes" })}
                onClick={closeAllMenus}
                className={`px-3 py-4 transition-colors hover:text-ink flex items-center gap-1 cursor-pointer ${
                  activeMenu === "footwear" ? "text-ink font-semibold" : ""
                }`}
              >
                <span>Footwear</span>
                <span
                  aria-hidden="true"
                  className={`text-[9px] transition-transform duration-200 ${activeMenu === "footwear" ? "rotate-180" : ""}`}
                >
                  ▾
                </span>
              </Link>
            </div>

            <Link
              href="/#pieces"
              className="px-3 py-4 transition-colors hover:text-ink"
            >
              Editorial
            </Link>

            <Link
              href={buildCatalogHref({ sort: "price-asc" })}
              onClick={closeAllMenus}
              className="px-3 py-4 transition-colors hover:text-ink flex items-center gap-1.5 cursor-pointer"
            >
              <span>Archive</span>
              <span className="rounded bg-terracotta/10 px-1.5 py-0.5 text-[9px] font-semibold text-terracotta-dark">
                Sale
              </span>
            </Link>
          </nav>
        </div>

        {/* Right Utilities */}
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <button
            type="button"
            onClick={() => setIsSearchOpen(true)}
            aria-label="Search catalog"
            className="flex min-h-[44px] min-w-[44px] items-center justify-center gap-1.5 p-2 text-ink-soft hover:text-ink transition-colors cursor-pointer shrink-0 group"
            title="Search catalog (Press /)"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="h-4 w-4 shrink-0 transition-transform group-hover:scale-105"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
              />
            </svg>
            <span className="type-label text-[11px] hidden xl:inline text-ink-soft font-medium">
              Search
            </span>
          </button>

          {/* User Account / Sign In */}
          {isAuthLoaded && user ? (
            <div className="relative group shrink-0">
              <Link
                href="/profile"
                className="shrink-0 whitespace-nowrap flex items-center gap-1.5 border border-border bg-paper px-2.5 py-1 text-xs text-ink shadow-sm hover:border-ink transition-colors"
                title="View Customer Profile"
              >
                <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-ink text-paper text-[9px] font-semibold">
                  {user.name.charAt(0)}
                </span>
                <span className="type-label text-[11px] whitespace-nowrap hidden sm:inline max-w-[80px] truncate">
                  {user.name.split(" ")[0]}
                </span>
              </Link>
            </div>
          ) : (
            <Link
              href="/login"
              className="type-label shrink-0 whitespace-nowrap flex items-center gap-1.5 border border-border bg-paper px-2.5 py-1 text-xs text-ink shadow-sm hover:border-ink hover:bg-canvas transition-colors"
              title="Member Sign In"
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                className="h-3.5 w-3.5 shrink-0 text-ink-soft"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"
                />
              </svg>
              <span className="text-[11px] whitespace-nowrap hidden sm:inline">
                Sign In
              </span>
            </Link>
          )}

          {/* Wishlist / Saved Pieces Button */}
          <button
            type="button"
            onClick={openWishlistDrawer}
            aria-label={`Saved wishlist with ${isWishlistLoaded ? wishlistCount : 0} items`}
            className="shrink-0 whitespace-nowrap group relative flex items-center gap-1.5 border border-border bg-paper px-2.5 py-1 text-xs font-semibold text-ink shadow-sm transition-all hover:border-ink hover:bg-canvas active:scale-95 cursor-pointer"
            title="View Saved Pieces"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className={`h-3.5 w-3.5 shrink-0 transition-colors ${
                wishlistCount > 0
                  ? "fill-ctrl-red text-ctrl-red"
                  : "fill-none text-ink group-hover:text-ctrl-red"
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
            <span className="type-label text-[11px] whitespace-nowrap hidden sm:inline">
              Saved
            </span>
            {isWishlistLoaded && wishlistCount > 0 && (
              <span className="pointer-events-none absolute -top-1.5 -right-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-ctrl-red px-1 text-[10px] font-bold text-paper tabular-nums shadow-xs">
                {wishlistCount}
              </span>
            )}
          </button>

          {/* Shopping Bag Button */}
          <button
            type="button"
            onClick={openDrawer}
            aria-label={`Shopping bag with ${isLoaded ? itemCount : 0} items`}
            className="shrink-0 whitespace-nowrap group relative flex items-center gap-2 border border-border bg-paper px-3 py-1 text-xs font-semibold text-ink shadow-sm transition-all hover:border-ink hover:bg-canvas active:scale-95 cursor-pointer"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="h-3.5 w-3.5 shrink-0 text-ink transition-colors"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z"
              />
            </svg>
            <span className="type-label text-[11px] whitespace-nowrap hidden sm:inline">
              Bag
            </span>
            {isLoaded && itemCount > 0 && (
              <span className="pointer-events-none absolute -top-1.5 -right-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-ctrl-red px-1 text-[10px] font-bold text-paper tabular-nums shadow-xs">
                {itemCount}
              </span>
            )}
          </button>
        </div>
      </div>

      {activeMenu && (
        <HeaderMegaMenu
          activeMenu={activeMenu}
          onCloseAll={closeAllMenus}
          onMouseEnter={clearMenuTimeout}
          onMouseLeave={handleMouseLeave}
        />
      )}

      {isMobileMenuOpen && (
        <HeaderMobileDrawer
          wishlistCount={wishlistCount}
          isWishlistLoaded={isWishlistLoaded}
          onClose={() => setIsMobileMenuOpen(false)}
          onCloseAll={closeAllMenus}
          onOpenWishlist={openWishlistDrawer}
        />
      )}
    </header>
  );
}
