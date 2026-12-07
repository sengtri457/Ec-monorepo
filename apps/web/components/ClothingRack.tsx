"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Product } from "@/types";
import { createSwingSystem, SwingSystem } from "@/lib/swing-system";
import { getProductPath } from "@/lib/seo";
import {
  getProductImageDimensions,
  getRackFrameAspectRatio,
} from "@/lib/image-dimensions";

export interface CapsuleCategory {
  id: string;
  name: string;
  subtitle: string;
  badge: string;
  productIds?: number[];
}

export const CAPSULE_CATEGORIES: CapsuleCategory[] = [
  {
    id: "core",
    name: "Wardrobe Essentials",
    subtitle: "Heavyweight boxy tees, clean mocknecks, and foundational layering tops.",
    badge: "Capsule 01: Core Basics",
    productIds: [1, 2, 3, 4],
  },
  {
    id: "outerwear",
    name: "Structured Layering",
    subtitle: "Double-breasted blazers, raw denim workjackets, and wool overshirts.",
    badge: "Capsule 02: Outer Layers",
    productIds: [5, 6, 7, 8],
  },
  {
    id: "knitwear",
    name: "Airy Knits",
    subtitle: "Light-gauge waffle thermals, relaxed cardigans, and breathable cotton pullovers.",
    badge: "Cotton Knits & Waffles",
    productIds: [9, 10, 11, 12],
  },
  {
    id: "denim",
    name: "Trousers & Denim",
    subtitle: "Relaxed tailored trousers, pleated studio pants, and comfortable soft-wash denim.",
    badge: "Trousers & Relaxed Fits",
    productIds: [13, 14, 15, 16],
  },
];

interface ClothingRackProps {
  products?: Product[];
}

export default function ClothingRack({ products }: ClothingRackProps) {
  const router = useRouter();
  const rackRef = useRef<HTMLDivElement>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const swingSystemRef = useRef<SwingSystem | null>(null);
  const isProgrammaticScrollRef = useRef<boolean>(false);

  const [activeCapsuleId, setActiveCapsuleId] = useState<string>("core");
  const [canScrollLeft, setCanScrollLeft] = useState<boolean>(false);
  const [canScrollRight, setCanScrollRight] = useState<boolean>(true);
  const [leavingSlug, setLeavingSlug] = useState<string | null>(null);

  // Group live backend products across the 4 capsules dynamically
  const sourceProducts = products && products.length > 0 ? products : [];
  const capsuleGroups = CAPSULE_CATEGORIES.map((capsule, idx) => {
    const start = (idx * 4) % (sourceProducts.length || 1);
    const slice = sourceProducts.slice(start, start + 4);
    return {
      capsule,
      products: slice.length > 0 ? slice : sourceProducts.slice(0, 4),
    };
  });

  const currentCapsule: CapsuleCategory =
    CAPSULE_CATEGORIES.find((c) => c.id === activeCapsuleId) ||
    CAPSULE_CATEGORIES[0];

  // Initialize on-demand swing physics on the normal rack
  useEffect(() => {
    if (!rackRef.current) return;

    const system = createSwingSystem(rackRef.current, {
      entrance: false,
      draught: false,
      stiffness: 60,
      damping: 2.4,
    });
    swingSystemRef.current = system;

    return () => {
      system.destroy();
      swingSystemRef.current = null;
    };
  }, []);

  // Update arrow buttons state
  const updateScrollState = useCallback(() => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const maxScroll = el.scrollWidth - el.clientWidth;
    setCanScrollLeft(el.scrollLeft > 20);
    setCanScrollRight(el.scrollLeft < maxScroll - 20);
  }, []);

  // Dynamic ScrollSpy: detect which capsule is currently centered on the rack
  const handleScroll = useCallback(() => {
    updateScrollState();

    if (isProgrammaticScrollRef.current) return;

    const container = scrollContainerRef.current;
    if (!container) return;

    const containerRect = container.getBoundingClientRect();
    const viewportCenterX = containerRect.left + containerRect.width / 2;

    let closestId = capsuleGroups[0].capsule.id;
    let minDistance = Infinity;

    capsuleGroups.forEach((group) => {
      const el = document.getElementById(`rack-section-${group.capsule.id}`);
      if (el) {
        const rect = el.getBoundingClientRect();
        const elCenter = rect.left + rect.width / 2;
        const dist = Math.abs(viewportCenterX - elCenter);
        if (dist < minDistance) {
          minDistance = dist;
          closestId = group.capsule.id;
        }
      }
    });

    if (closestId && closestId !== activeCapsuleId) {
      setActiveCapsuleId(closestId);
    }
  }, [capsuleGroups, activeCapsuleId, updateScrollState]);

  useEffect(() => {
    updateScrollState();
    window.addEventListener("resize", updateScrollState);
    return () => window.removeEventListener("resize", updateScrollState);
  }, [updateScrollState]);

  // Click tab: smoothly slide clothes along the fixed rail directly to that capsule
  const handleTabClick = (capsuleId: string) => {
    isProgrammaticScrollRef.current = true;
    setActiveCapsuleId(capsuleId);

    const container = scrollContainerRef.current;
    const target = document.getElementById(`rack-section-${capsuleId}`);

    if (container && target) {
      const targetLeft =
        target.offsetLeft - (container.clientWidth > 768 ? 48 : 16);
      container.scrollTo({
        left: Math.max(0, targetLeft),
        behavior: "smooth",
      });
    }

    setTimeout(() => {
      isProgrammaticScrollRef.current = false;
      updateScrollState();
    }, 550);
  };

  // Arrow button clicks
  const handleScrollBy = (direction: "left" | "right") => {
    const container = scrollContainerRef.current;
    if (!container) return;
    const distance = container.clientWidth * 0.7;
    container.scrollBy({
      left: direction === "left" ? -distance : distance,
      behavior: "smooth",
    });
  };

  // Wheel horizontal mapping
  const handleWheel = (e: React.WheelEvent<HTMLDivElement>) => {
    if (Math.abs(e.deltaY) > Math.abs(e.deltaX) && scrollContainerRef.current) {
      scrollContainerRef.current.scrollLeft += e.deltaY * 0.9;
    }
  };

  const handlePointerEnter = (
    index: number,
    event?: React.PointerEvent<HTMLAnchorElement>,
  ) => {
    const dir = event && event.movementX < 0 ? 1 : -1;
    swingSystemRef.current?.push(index, 28 * dir);
  };

  const handleGarmentClick = (
    e: React.MouseEvent<HTMLAnchorElement>,
    product: Product,
  ) => {
    e.preventDefault();
    const targetPath = getProductPath(product);
    setLeavingSlug(String(product.id));
    setTimeout(() => {
      router.push(targetPath);
    }, 380);
  };

  let globalItemIdx = 0;

  return (
    <section className="studio-sweep relative flex flex-col gap-5 sm:gap-8 overflow-x-clip px-[clamp(1rem,4vw,3.5rem)] pt-5 sm:pt-8 pb-6 sm:pb-10">
      {/* Soft Ambient Studio Spotlight on the Wall */}
      <div className="studio-spotlight-backdrop" aria-hidden="true" />

      {/* Refined Minimalist Atelier Header */}
      <div className="flex flex-col items-center text-center px-4 relative z-10 max-w-2xl mx-auto">
        {/* Dynamic Capsule Badge */}
        <span className="text-[10px] font-semibold tracking-widest uppercase text-terracotta bg-terracotta/5 border border-terracotta/20 px-3 py-1 rounded-full mb-2 inline-flex items-center gap-1.5 transition-all duration-300">
          <span className="h-1.5 w-1.5 rounded-full bg-terracotta animate-pulse" />
          {currentCapsule.badge}
        </span>

        {/* Display Title */}
        <h1 className="type-display text-[clamp(2rem,4vw,3.5rem)] font-normal tracking-tight text-ink text-balance leading-[1.1]">
          Minimalism for <span className="block sm:inline">Everyday Living</span>
        </h1>

        {/* Dynamic Editorial Subtitle */}
        <p className="mt-2 text-xs sm:text-sm text-ink-soft max-w-md text-balance leading-relaxed min-h-[2.5rem] flex items-center justify-center transition-opacity duration-300">
          {currentCapsule.subtitle}
        </p>

        {/* Capsule Navigation Tabs (ScrollSpy Synced) */}
        <div
          role="tablist"
          aria-label="Collection capsules"
          className="mt-6 inline-flex max-w-[calc(100vw-2rem)] items-center gap-1.5 sm:gap-2.5 p-1 sm:p-1.5 rounded-full border border-border/80 bg-paper/90 backdrop-blur-xs shadow-xs overflow-x-auto scrollbar-none"
        >
          {CAPSULE_CATEGORIES.map((capsule) => {
            const isActive = activeCapsuleId === capsule.id;
            return (
              <button
                key={capsule.id}
                role="tab"
                type="button"
                aria-selected={isActive}
                onClick={() => handleTabClick(capsule.id)}
                className={`group relative flex items-center gap-1.5 sm:gap-2 rounded-full px-3.5 sm:px-4.5 py-1.5 sm:py-2 text-[11px] sm:text-xs font-medium tracking-wider whitespace-nowrap transition-all duration-200 cursor-pointer select-none ${
                  isActive
                    ? "bg-[#1a1a1a] text-[#ffffff] shadow-sm font-semibold"
                    : "text-ink-soft hover:text-ink hover:bg-surface/80"
                }`}
              >
                {isActive && (
                  <span className="h-1.5 w-1.5 rounded-full bg-terracotta shrink-0 animate-pulse" />
                )}
                <span className={isActive ? "text-[#ffffff]" : ""}>
                  {capsule.name}
                </span>
                <span
                  className={`text-[10px] ${
                    isActive ? "text-white/70" : "text-ink-soft/70"
                  }`}
                >
                  ({capsule.productIds?.length ?? 4})
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Normal Physical Clothes Rack with Horizontal Sliding Hangers */}
      <div className="relative z-10 mt-6 sm:mt-10 py-4 sm:py-8">
        {/* Floating Left Navigation Arrow Button */}
        {canScrollLeft && (
          <button
            type="button"
            aria-label="Slide left on rail"
            onClick={() => handleScrollBy("left")}
            className="absolute left-1 sm:left-6 top-1/2 -translate-y-1/2 z-30 h-8 w-8 sm:h-11 sm:w-11 rounded-full border border-border bg-paper/95 backdrop-blur-sm shadow-md flex items-center justify-center text-ink hover:bg-charcoal hover:text-white transition-all cursor-pointer text-xs sm:text-sm"
          >
            <span>&larr;</span>
          </button>
        )}

        {/* Floating Right Navigation Arrow Button */}
        {canScrollRight && (
          <button
            type="button"
            aria-label="Slide right on rail"
            onClick={() => handleScrollBy("right")}
            className="absolute right-1 sm:right-6 top-1/2 -translate-y-1/2 z-30 h-8 w-8 sm:h-11 sm:w-11 rounded-full border border-border bg-paper/95 backdrop-blur-sm shadow-md flex items-center justify-center text-ink hover:bg-charcoal hover:text-white transition-all cursor-pointer text-xs sm:text-sm"
          >
            <span>&rarr;</span>
          </button>
        )}

        {/* Normal Physical Rack Frame */}
        <div ref={rackRef} className="rack relative">
          {/* Stationary Chrome Rail spanning across the screen */}
          <div className="rail" aria-hidden="true" />

          {/* Hangers Sliding Horizontally Along the Rail */}
          <div
            ref={scrollContainerRef}
            onScroll={handleScroll}
            onWheel={handleWheel}
            className="rack-slider-viewport scrollbar-none"
          >
            <div className="rack-slider-track">
              {capsuleGroups.map((group) => (
                <div
                  key={group.capsule.id}
                  id={`rack-section-${group.capsule.id}`}
                  data-capsule-section={group.capsule.id}
                  className="flex items-stretch gap-6 sm:gap-10 snap-start"
                >
                  {group.products.map((product) => {
                    const currentIdx = globalItemIdx++;
                    const isLeaving = leavingSlug === String(product.id);
                    const dims = getProductImageDimensions(
                      product.thumbnail,
                      product.imageWidth,
                      product.imageHeight,
                    );
                    const frameRatio = getRackFrameAspectRatio(dims);

                    return (
                      <div
                        key={product.id}
                        data-cell="true"
                        className="rack-cell"
                        style={
                          {
                            "--i": currentIdx,
                          } as React.CSSProperties
                        }
                      >
                        <a
                          href={getProductPath(product)}
                          onClick={(e) => handleGarmentClick(e, product)}
                          onPointerEnter={(e) => handlePointerEnter(currentIdx, e)}
                          onFocus={() => handlePointerEnter(currentIdx)}
                          className="garment group cursor-pointer"
                          data-leaving={isLeaving ? "true" : undefined}
                          aria-label={`View ${product.title} on hanger, ${
                            product.fabric || product.category
                          }`}
                        >
                          <span
                            data-swing="true"
                            className="garment-swing garment-frame"
                            style={{ "--ar": frameRatio } as React.CSSProperties}
                          >
                            <Image
                              src={product.thumbnail}
                              width={dims.width}
                              height={dims.height}
                              alt={`${product.title} on hanger`}
                              priority={currentIdx === 0}
                              fetchPriority={currentIdx === 0 ? "high" : undefined}
                              loading={
                                currentIdx === 0
                                  ? undefined
                                  : currentIdx < 2
                                    ? "eager"
                                    : "lazy"
                              }
                              className="garment-img"
                              sizes="(min-width: 1024px) 280px, (min-width: 768px) 240px, 200px"
                            />
                          </span>

                          {/* Tactile Swing Tag on Red Thread */}
                          <div className="tag" aria-hidden="true">
                            <div className="tag-thread" />
                            <div className="tag-card border border-border bg-paper shadow-sm">
                              <span className="text-[9px] font-semibold tracking-wider text-ink-soft uppercase block">
                                {product.category}
                              </span>
                              <p className="text-xs font-semibold mt-0.5 leading-tight text-ink font-sans">
                                {product.title}
                              </p>
                              <p className="text-xs text-terracotta mt-1 font-semibold tabular-nums">
                                ${product.price.toFixed(2)}
                              </p>
                            </div>
                          </div>
                        </a>

                        {/* Mobile Touch Caption (Always visible on mobile/tablets where mouse hover is absent) */}
                        <div className="mt-2.5 flex flex-col items-center text-center px-1 md:hidden max-w-[170px] pointer-events-none select-none">
                          <span className="text-[9px] font-semibold tracking-wider uppercase text-ink-soft">
                            {product.category}
                          </span>
                          <span className="type-display text-xs text-ink font-semibold line-clamp-1 mt-0.5">
                            {product.title}
                          </span>
                          <span className="text-[11px] font-bold tabular-nums text-terracotta mt-0.5">
                            ${product.price.toFixed(2)}
                          </span>
                        </div>

                        {/* Dynamic Floor Shadow */}
                        <span
                          data-shadow="true"
                          className="floor-shadow"
                          aria-hidden="true"
                        />
                      </div>
                    );
                  })}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Atmospheric Footer Hints */}
      <footer className="flex flex-col items-center justify-center pb-2 pt-2 gap-2 relative z-10">
        <div className="inline-flex items-center gap-2 rounded-full border border-border bg-paper/90 px-3.5 py-1 shadow-xs text-[11px] text-ink-soft">
          <span>&larr; Drag or swipe rail to explore pieces &rarr;</span>
        </div>

        <Link
          href="/catalog"
          className="group flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider text-ink-soft hover:text-ink transition-colors mt-0.5"
        >
          <span>Explore Full Store Catalog</span>
          <span className="transition-transform group-hover:translate-x-0.5">
            &rarr;
          </span>
        </Link>
      </footer>
    </section>
  );
}
