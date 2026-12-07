"use client";

/**
 * Lightweight client button for smooth scrolling back to top of page.
 */
export default function ScrollToTopButton() {
  return (
    <button
      type="button"
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      className="type-label cursor-pointer text-xs text-paper/80 hover:text-paper hover:underline underline-offset-4 flex items-center gap-1.5 transition-colors"
      aria-label="Scroll back to top of page"
    >
      <span>Back to top</span>
      <span aria-hidden="true" className="text-sm">
        ↑
      </span>
    </button>
  );
}
