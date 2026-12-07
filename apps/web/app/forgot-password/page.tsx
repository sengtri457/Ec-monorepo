"use client";

import { useState } from "react";
import Link from "next/link";
import { requestPasswordReset } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    if (!email.trim()) {
      setError("Please enter your email address.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await requestPasswordReset(email.trim());
      setMessage(
        res.message || "If an account exists for that email, a reset link has been sent."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to process password reset request.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md px-4 py-16 sm:px-6">
      <div className="text-center mb-8">
        <span className="type-label text-xs uppercase tracking-widest text-ink-soft">
          Account Recovery
        </span>
        <h1 className="type-display mt-2 text-3xl font-normal text-ink">
          Reset Password
        </h1>
        <p className="mt-2 text-xs text-ink-soft">
          Enter your registered email and we will send a single-use reset link valid for 15 minutes.
        </p>
      </div>

      <div className="border border-border bg-paper p-6 sm:p-8 shadow-sm">
        {error && (
          <div role="alert" className="mb-4 border border-ctrl-red/40 bg-ctrl-red/10 p-3 text-xs text-ctrl-red">
            {error}
          </div>
        )}
        {message && (
          <div role="status" className="mb-4 border border-sage/40 bg-sage/10 p-3 text-xs text-sage">
            {message}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="reset-email" className="type-label block text-xs uppercase tracking-wider text-ink mb-1.5">
              Email Address
            </label>
            <input
              id="reset-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="e.g. sophea.chan@gmail.com"
              className="w-full border border-border bg-canvas px-3.5 py-2.5 text-xs text-ink placeholder:text-ink-soft/50 focus:border-ink focus:outline-hidden"
            />
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="type-label w-full bg-ink py-3 text-xs uppercase tracking-widest text-paper hover:bg-ink-soft transition-colors cursor-pointer disabled:opacity-50"
          >
            {isSubmitting ? "Sending Link..." : "Send Reset Link"}
          </button>
        </form>

        <div className="mt-6 text-center">
          <Link href="/login" className="text-xs text-ink-soft underline hover:text-ink">
            Return to Sign In
          </Link>
        </div>
      </div>
    </div>
  );
}
