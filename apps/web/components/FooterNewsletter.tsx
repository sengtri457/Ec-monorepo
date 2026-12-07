"use client";

import { useState } from "react";

/**
 * Interactive capsule email subscription island inside the static RSC Footer.
 */
export default function FooterNewsletter() {
  const [email, setEmail] = useState("");
  const [isSubscribed, setIsSubscribed] = useState(false);

  const handleSubscribe = (e: React.FormEvent) => {
    e.preventDefault();
    if (email.trim() && email.includes("@")) {
      setIsSubscribed(true);
    }
  };

  return (
    <div className="lg:col-span-5 flex flex-col justify-between rounded-sm border border-paper/15 bg-paper/[0.03] p-6 sm:p-7 backdrop-blur-sm">
      <div>
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold uppercase tracking-widest text-terracotta-light">
            Private Client Capsule
          </span>
          <span className="text-[10px] font-medium text-paper/75">
            EST. PHNOM PENH
          </span>
        </div>
        <p className="mt-2 text-base font-medium text-paper">
          Receive Early Access &amp; Editorial Drops
        </p>
        <p className="mt-1.5 text-xs text-paper/75 leading-relaxed font-sans">
          Subscribe for private capsule drop alerts, priority restocks, and local styling advice. Enjoy 10% off your inaugural order.
        </p>
      </div>

      <div className="mt-5">
        {isSubscribed ? (
          <div className="rounded border border-sage/40 bg-sage/10 p-3.5 text-xs text-paper">
            <div className="flex items-center gap-2 text-emerald-300">
              <span>✓</span>
              <span className="font-semibold uppercase tracking-wider">
                Welcome to the Capsule
              </span>
            </div>
            <p className="mt-1 text-[11px] text-paper/85">
              Use code{" "}
              <strong className="text-paper underline tracking-wider font-bold">
                WELCOME10
              </strong>{" "}
              at checkout for 10% off.
            </p>
          </div>
        ) : (
          <form
            onSubmit={handleSubscribe}
            className="flex flex-col sm:flex-row gap-2"
          >
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Enter email for private drops..."
              aria-label="Email address for private drops"
              className="flex-1 rounded-none border border-paper/25 bg-paper/5 px-3.5 py-2.5 text-xs text-paper placeholder:text-paper/65 focus:border-paper focus:bg-paper/10 focus:outline-none transition-colors"
            />
            <button
              type="submit"
              className="type-label cursor-pointer whitespace-nowrap bg-paper px-5 py-2.5 text-xs tracking-wider text-ink hover:bg-terracotta-dark hover:text-paper transition-colors font-medium shrink-0"
            >
              Join Capsule
            </button>
          </form>
        )}
        <span className="mt-2.5 block text-[10px] text-paper/75">
          No spam. Unsubscribe anytime with one tap.
        </span>
      </div>
    </div>
  );
}
