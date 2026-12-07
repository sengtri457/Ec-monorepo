"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { buildCatalogHref } from "@/lib/catalog-links";

interface HeaderSearchOverlayProps {
  onClose: () => void;
  onCloseAll: () => void;
}

const TRENDING_SEARCH_TAGS = [
  "Linen Overshirt",
  "Raw Denim",
  "Relaxed Blazer",
  "Heavyweight Tee",
  "Kampot Robe",
  "Khmer Kroma",
];

/**
 * Full-width catalog search bar and trending suggestions loaded on demand.
 */
export default function HeaderSearchOverlay({
  onClose,
  onCloseAll,
}: HeaderSearchOverlayProps) {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState("");
  const searchInputRef = useRef<HTMLInputElement>(null);
  const searchOverlayRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    searchInputRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };

    const handleClickOutside = (e: MouseEvent) => {
      if (
        searchOverlayRef.current &&
        !searchOverlayRef.current.contains(e.target as Node)
      ) {
        onClose();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handleClickOutside);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [onClose]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    const href = buildCatalogHref({ search: searchQuery.trim() });
    onCloseAll();
    setSearchQuery("");
    router.push(href);
  };

  return (
    <div
      ref={searchOverlayRef}
      className="absolute inset-0 z-50 flex items-center bg-paper/98 backdrop-blur-md px-4 sm:px-6 lg:px-8 border-b border-border shadow-md"
    >
      <div className="mx-auto flex h-full w-full max-w-7xl items-center gap-3">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          className="h-4 w-4 shrink-0 text-ink"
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

        <form
          onSubmit={handleSearchSubmit}
          className="flex-1 flex items-center gap-2"
        >
          <input
            ref={searchInputRef}
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search pieces, fabrics, styles, or collections (e.g. linen shirt, denim, relaxed blazer)..."
            className="w-full bg-transparent text-xs sm:text-sm font-sans tracking-tight text-ink placeholder:text-placeholder focus:outline-none"
          />
          {searchQuery.trim().length > 0 && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              className="p-1 text-ink-soft hover:text-ink transition-colors cursor-pointer"
              aria-label="Clear search input"
            >
              <svg
                className="h-3.5 w-3.5"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            </button>
          )}
          <button
            type="submit"
            className="shrink-0 rounded bg-ink px-3 py-1.5 text-xs font-medium text-paper hover:bg-ink/90 transition-colors cursor-pointer"
          >
            Search
          </button>
        </form>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close search"
          className="shrink-0 flex items-center gap-1.5 rounded border border-border bg-canvas/50 px-2.5 py-1 text-xs font-medium text-ink-soft hover:text-ink hover:bg-canvas transition-colors cursor-pointer"
        >
          <span>Close</span>
          <kbd className="hidden sm:inline rounded border border-border bg-paper px-1 py-0.5 text-[9px] text-ink-soft">
            ESC
          </kbd>
        </button>
      </div>

      {/* Trending Suggestions Dropdown Tray */}
      <div className="absolute top-full left-0 w-full border-b border-border bg-paper/98 backdrop-blur-md shadow-lg py-2.5 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-2">
          <span className="text-[10px] font-semibold uppercase tracking-widest text-ink-soft mr-1">
            Trending:
          </span>
          {TRENDING_SEARCH_TAGS.map((tag) => (
            <Link
              key={tag}
              href={buildCatalogHref({ search: tag })}
              onClick={onCloseAll}
              className="rounded-full border border-border bg-canvas/50 px-2.5 py-0.5 text-[11px] font-medium text-ink transition-colors hover:border-ink hover:bg-canvas cursor-pointer"
            >
              {tag}
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
