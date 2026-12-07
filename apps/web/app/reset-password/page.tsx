"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { confirmPasswordReset } from "@/lib/api";

function ResetPasswordContent() {
  const searchParams = useSearchParams();
  const initialToken = searchParams.get("token") || "";

  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);

    if (!token.trim()) {
      setError("Missing or invalid password reset token.");
      return;
    }
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await confirmPasswordReset({
        token: token.trim(),
        new_password: newPassword,
      });
      setMessage(res.message || "Password has been reset successfully.");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reset token is invalid or has expired.");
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
          Choose New Password
        </h1>
        <p className="mt-2 text-xs text-ink-soft">
          Enter a new password of at least 8 characters to complete your reset.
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
          {!initialToken && (
            <div>
              <label htmlFor="reset-token" className="type-label block text-xs uppercase tracking-wider text-ink mb-1.5">
                Reset Token
              </label>
              <input
                id="reset-token"
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Paste reset token"
                className="w-full border border-border bg-canvas px-3.5 py-2.5 text-xs text-ink focus:border-ink focus:outline-hidden"
              />
            </div>
          )}

          <div>
            <label htmlFor="new-password" className="type-label block text-xs uppercase tracking-wider text-ink mb-1.5">
              New Password
            </label>
            <input
              id="new-password"
              type="password"
              required
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="At least 8 characters"
              className="w-full border border-border bg-canvas px-3.5 py-2.5 text-xs text-ink focus:border-ink focus:outline-hidden"
            />
          </div>

          <div>
            <label htmlFor="confirm-password" className="type-label block text-xs uppercase tracking-wider text-ink mb-1.5">
              Confirm Password
            </label>
            <input
              id="confirm-password"
              type="password"
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter password"
              className="w-full border border-border bg-canvas px-3.5 py-2.5 text-xs text-ink focus:border-ink focus:outline-hidden"
            />
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="type-label w-full bg-ink py-3 text-xs uppercase tracking-widest text-paper hover:bg-ink-soft transition-colors cursor-pointer disabled:opacity-50"
          >
            {isSubmitting ? "Updating Password..." : "Set New Password"}
          </button>
        </form>

        <div className="mt-6 text-center">
          <Link href="/login" className="text-xs text-ink-soft underline hover:text-ink">
            Proceed to Sign In
          </Link>
        </div>
      </div>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="p-12 text-center text-xs text-ink-soft">Loading...</div>}>
      <ResetPasswordContent />
    </Suspense>
  );
}
