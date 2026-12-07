"use client";

import Image from "next/image";
import Link from "next/link";
import { buildCatalogHref, MegaMenuKey } from "@/lib/catalog-links";

interface HeaderMegaMenuProps {
  activeMenu: Exclude<MegaMenuKey, null>;
  onCloseAll: () => void;
  onMouseEnter: () => void;
  onMouseLeave: () => void;
}

/**
 * Desktop category mega-menu dropdown loaded lazily on navigation hover.
 */
export default function HeaderMegaMenu({
  activeMenu,
  onCloseAll,
  onMouseEnter,
  onMouseLeave,
}: HeaderMegaMenuProps) {
  return (
    <div
      className="absolute top-full left-0 w-full border-b border-border bg-paper/98 backdrop-blur-md shadow-xl transition-all duration-200 z-50"
      onMouseEnter={onMouseEnter}
      onMouseLeave={onMouseLeave}
    >
      <div className="mx-auto max-w-7xl px-8 py-8">
        {/* MEN MEGA MENU */}
        {activeMenu === "men" && (
          <div className="grid grid-cols-12 gap-8">
            <div className="col-span-3 space-y-4">
              <h3 className="text-[10px] font-semibold uppercase tracking-widest text-ink-soft border-b border-border pb-2">
                Apparel &amp; Knitwear
              </h3>
              <ul className="space-y-2.5 text-xs">
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "men",
                      subcategory: "tshirt",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Heavyweight Long-Staple Tees
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "men",
                      subcategory: "sweater",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Thermal Knitwear &amp; Sweaters
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "men",
                      subcategory: "hoodies",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    French Terry Relaxed Hoodies
                  </Link>
                </li>
                <li className="pt-2">
                  <Link
                    href={buildCatalogHref({ audience: "men", dept: "clothes" })}
                    onClick={onCloseAll}
                    className="text-[11px] font-semibold text-terracotta-dark hover:underline block text-left"
                  >
                    View All Men&apos;s Apparel &rarr;
                  </Link>
                </li>
              </ul>
            </div>

            <div className="col-span-3 space-y-4">
              <h3 className="text-[10px] font-semibold uppercase tracking-widest text-ink-soft border-b border-border pb-2">
                Tailoring &amp; Trousers
              </h3>
              <ul className="space-y-2.5 text-xs">
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "men",
                      subcategory: "sweater",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Double Pleated Raw Denim
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({ audience: "men", dept: "shoes" })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Curated Footwear &amp; Icons
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "men",
                      dept: "accessories",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Signature Leather Accessories
                  </Link>
                </li>
                <li className="pt-2">
                  <Link
                    href={buildCatalogHref({ audience: "men" })}
                    onClick={onCloseAll}
                    className="text-[11px] font-semibold text-terracotta-dark hover:underline block text-left"
                  >
                    Complete Men&apos;s Catalog &rarr;
                  </Link>
                </li>
              </ul>
            </div>

            <div className="col-span-6 border-l border-border pl-8">
              <div className="border border-border bg-canvas/40 p-5 flex items-center justify-between gap-6">
                <div className="space-y-2 max-w-xs">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-terracotta-dark">
                    Capsule Spotlight
                  </span>
                  <h4 className="type-display text-base font-semibold text-ink">
                    The Autumn Menswear Uniform
                  </h4>
                  <p className="text-xs text-ink-soft leading-relaxed">
                    Handcrafted raw denim jackets paired with waffle thermal
                    layers. Designed for understated poise.
                  </p>
                  <Link
                    href="/#pieces"
                    onClick={onCloseAll}
                    className="type-label inline-flex items-center gap-1.5 text-xs text-ink hover:text-terracotta-dark font-semibold pt-1"
                  >
                    <span>Explore Autumn Lookbook</span>
                    <span>&rarr;</span>
                  </Link>
                </div>

                <div className="relative h-28 w-24 shrink-0 overflow-hidden border border-border bg-paper">
                  <Image
                    src="/collection/ctrl-blazer.webp"
                    alt="Autumn Menswear Look"
                    fill
                    sizes="96px"
                    className="object-cover"
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* WOMEN MEGA MENU */}
        {activeMenu === "women" && (
          <div className="grid grid-cols-12 gap-8">
            <div className="col-span-3 space-y-4">
              <h3 className="text-[10px] font-semibold uppercase tracking-widest text-ink-soft border-b border-border pb-2">
                Essentials &amp; Linen
              </h3>
              <ul className="space-y-2.5 text-xs">
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "women",
                      subcategory: "tshirt",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Organic Cotton Everyday Tees
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "women",
                      subcategory: "sweater",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Tactile Fine-Knit Sweaters
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "women",
                      subcategory: "hoodies",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Cropped &amp; Oversized Layers
                  </Link>
                </li>
                <li className="pt-2">
                  <Link
                    href={buildCatalogHref({
                      audience: "women",
                      dept: "clothes",
                    })}
                    onClick={onCloseAll}
                    className="text-[11px] font-semibold text-terracotta-dark hover:underline block text-left"
                  >
                    View All Women&apos;s Tops &rarr;
                  </Link>
                </li>
              </ul>
            </div>

            <div className="col-span-3 space-y-4">
              <h3 className="text-[10px] font-semibold uppercase tracking-widest text-ink-soft border-b border-border pb-2">
                Silhouettes &amp; Footwear
              </h3>
              <ul className="space-y-2.5 text-xs">
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "women",
                      dept: "clothes",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Relaxed Pleated Trousers
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({ audience: "women", dept: "shoes" })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Curated Low-Profile Trainers
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({
                      audience: "women",
                      dept: "accessories",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Minimalist Wool Scarves &amp; Hats
                  </Link>
                </li>
                <li className="pt-2">
                  <Link
                    href={buildCatalogHref({ audience: "women" })}
                    onClick={onCloseAll}
                    className="text-[11px] font-semibold text-terracotta-dark hover:underline block text-left"
                  >
                    Complete Women&apos;s Catalog &rarr;
                  </Link>
                </li>
              </ul>
            </div>

            <div className="col-span-6 border-l border-border pl-8">
              <div className="border border-border bg-canvas/40 p-5 flex items-center justify-between gap-6">
                <div className="space-y-2 max-w-xs">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-sage">
                    Conscious Material
                  </span>
                  <h4 className="type-display text-base font-semibold text-ink">
                    Accessible Conscious Luxury
                  </h4>
                  <p className="text-xs text-ink-soft leading-relaxed">
                    Natural European linen and chemical-free dyes. Silhouettes
                    tailored to drape naturally day-to-night.
                  </p>
                  <Link
                    href="/#pieces"
                    onClick={onCloseAll}
                    className="type-label inline-flex items-center gap-1.5 text-xs text-ink hover:text-terracotta-dark font-semibold pt-1"
                  >
                    <span>Discover Capsule Pieces</span>
                    <span>&rarr;</span>
                  </Link>
                </div>

                <div className="relative h-28 w-24 shrink-0 overflow-hidden border border-border bg-paper">
                  <Image
                    src="/collection/ctrl-sweater.webp"
                    alt="Women's Sustainable Knit"
                    fill
                    sizes="96px"
                    className="object-cover"
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* FOOTWEAR MEGA MENU */}
        {activeMenu === "footwear" && (
          <div className="grid grid-cols-12 gap-8">
            <div className="col-span-3 space-y-4">
              <h3 className="text-[10px] font-semibold uppercase tracking-widest text-ink-soft border-b border-border pb-2">
                Curated Icon Series
              </h3>
              <ul className="space-y-2.5 text-xs">
                <li>
                  <Link
                    href={buildCatalogHref({
                      dept: "shoes",
                      subcategory: "lifestyle",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Low-Profile Retro Trainers
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({
                      dept: "shoes",
                      subcategory: "running",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Heritage Runner Silhouettes
                  </Link>
                </li>
                <li>
                  <Link
                    href={buildCatalogHref({
                      dept: "shoes",
                      subcategory: "basketball",
                    })}
                    onClick={onCloseAll}
                    className="text-ink hover:text-terracotta-dark transition-colors block text-left"
                  >
                    Court Heritage Icons
                  </Link>
                </li>
                <li className="pt-2">
                  <Link
                    href={buildCatalogHref({ dept: "shoes" })}
                    onClick={onCloseAll}
                    className="text-[11px] font-semibold text-terracotta-dark hover:underline block text-left"
                  >
                    View Entire Footwear Rack &rarr;
                  </Link>
                </li>
              </ul>
            </div>

            <div className="col-span-4 space-y-4">
              <h3 className="text-[10px] font-semibold uppercase tracking-widest text-ink-soft border-b border-border pb-2">
                Editorial Fit Guides &amp; Care
              </h3>
              <div className="space-y-3 text-xs">
                <div className="border border-border bg-canvas/30 p-3">
                  <p className="font-semibold text-ink text-[11px]">
                    The Samba &amp; Retro Fit Chart
                  </p>
                  <p className="text-[11px] text-ink-soft mt-0.5">
                    True-to-size recommendations for low-profile leather
                    classics.
                  </p>
                </div>
                <div className="border border-border bg-canvas/30 p-3">
                  <p className="font-semibold text-ink text-[11px]">
                    Natural Suede &amp; Leather Care
                  </p>
                  <p className="text-[11px] text-ink-soft mt-0.5">
                    Preserving tactile nap and patina through seasonal wear.
                  </p>
                </div>
              </div>
            </div>

            <div className="col-span-5 border-l border-border pl-8">
              <div className="border border-border bg-canvas/40 p-5 flex items-center justify-between gap-6">
                <div className="space-y-2 max-w-xs">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-terracotta-dark">
                    Curated Footwear
                  </span>
                  <h4 className="type-display text-base font-semibold text-ink">
                    Icons Reimagined
                  </h4>
                  <p className="text-xs text-ink-soft leading-relaxed">
                    Hand-selected sneaker icons paired effortlessly with our
                    relaxed tailoring.
                  </p>
                  <Link
                    href={buildCatalogHref({ dept: "shoes" })}
                    onClick={onCloseAll}
                    className="type-label inline-flex items-center gap-1.5 text-xs text-ink hover:text-terracotta-dark font-semibold pt-1"
                  >
                    <span>Shop Verified Footwear</span>
                    <span>&rarr;</span>
                  </Link>
                </div>

                <div className="relative h-28 w-24 shrink-0 overflow-hidden border border-border bg-paper">
                  <Image
                    src="/collection/ctrl-jeans.webp"
                    alt="Footwear and Trousers Curation"
                    fill
                    sizes="96px"
                    className="object-cover"
                  />
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
