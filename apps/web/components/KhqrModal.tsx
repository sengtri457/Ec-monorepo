"use client";

import React, { useState, useEffect, useRef } from "react";
import { checkPaymentStatus, refreshKhqrPayment, verifyPayment } from "@/lib/api";
import { buildBakongKhqr } from "@/lib/khqr";
import BakongKhqrCard from "@/components/BakongKhqrCard";

interface KhqrModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (orderNumber: string) => void;
  paymentId: string;
  orderNumber: string;
  orderToken?: string;
  khqrPayload: string;
  merchantName?: string;
  expiresAt?: string;
  amountUsd: number;
  amountKhr: number;
}

function computeSecondsRemaining(expiresAt?: string, fallbackSeconds = 900): number {
  if (!expiresAt) return fallbackSeconds;
  const diff = Math.floor((new Date(expiresAt).getTime() - Date.now()) / 1000);
  return Math.max(0, diff);
}

export default function KhqrModal({
  isOpen,
  onClose,
  onSuccess,
  paymentId,
  orderNumber,
  orderToken,
  khqrPayload,
  merchantName,
  expiresAt,
  amountUsd,
  amountKhr,
}: KhqrModalProps) {
  const [secondsRemaining, setSecondsRemaining] = useState(() =>
    computeSecondsRemaining(expiresAt, 300)
  );
  const [refreshedState, setRefreshedState] = useState<{
    paymentId: string;
    payload: string;
  } | null>(null);
  const [isPaid, setIsPaid] = useState(false);
  const [isSimulating, setIsSimulating] = useState(false);
  const [isCheckingNow, setIsCheckingNow] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [verifyError, setVerifyError] = useState<string | null>(null);
  const [verificationState, setVerificationState] = useState<string | null>(null);
  const [providerWarning, setProviderWarning] = useState<string | null>(null);
  const [liveMerchantName, setLiveMerchantName] = useState<string | undefined>(merchantName);

  const pollIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const onSuccessRef = useRef(onSuccess);
  const demoPaymentEnabled = process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT === "true";
  const isRateLimited = verificationState === "provider_rate_limited";
  const isDemoMode =
    demoPaymentEnabled &&
    verificationState !== "ok" &&
    verificationState !== "provider_auth_error" &&
    verificationState !== "provider_rate_limited" &&
    verificationState !== "provider_unavailable" &&
    verificationState !== "order_sync_error";
  const resolvedMerchantName =
    liveMerchantName ||
    merchantName ||
    process.env.NEXT_PUBLIC_BAKONG_MERCHANT_NAME ||
    "Clothes Apparel Co";
  const currentPayload =
    refreshedState && refreshedState.paymentId === paymentId
      ? refreshedState.payload
      : khqrPayload;
  const isExpired = secondsRemaining <= 0;

  useEffect(() => {
    onSuccessRef.current = onSuccess;
  }, [onSuccess]);

  const triggerVerification = async (mode: "demo" | "live") => {
    if (!paymentId || isSimulating || isCheckingNow) return;
    if (mode === "demo" && !demoPaymentEnabled) return;

    const setBusy = mode === "demo" ? setIsSimulating : setIsCheckingNow;
    setBusy(true);
    setVerifyError(null);
    try {
      await verifyPayment(paymentId, orderToken);
      setIsPaid(true);
      setProviderWarning(null);
      if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
      setTimeout(() => {
        onSuccessRef.current(orderNumber);
      }, 1200);
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Payment verification failed. Please scan the QR code or try again.";
      setVerifyError(msg);
    } finally {
      setBusy(false);
    }
  };

  const handleSimulatePayment = () => triggerVerification("demo");
  const handleManualCheck = () => triggerVerification("live");

  const handleRefreshQr = async () => {
    if (!paymentId || isRefreshing) return;
    setIsRefreshing(true);
    setVerifyError(null);
    try {
      const refreshed = await refreshKhqrPayment(paymentId, orderToken);
      if (refreshed.khqr_payload) {
        setRefreshedState({ paymentId, payload: refreshed.khqr_payload });
      }
      setSecondsRemaining(computeSecondsRemaining(refreshed.expires_at, 900));
      setVerificationState(null);
      setProviderWarning(null);
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Unable to refresh KHQR code. Please retry or return to checkout.";
      setVerifyError(msg);
    } finally {
      setIsRefreshing(false);
    }
  };

  const activePayload = React.useMemo(() => {
    if (currentPayload) return currentPayload;

    const accountId =
      process.env.NEXT_PUBLIC_BAKONG_ACCOUNT_ID ||
      process.env.BAKONG_ACCOUNT_ID ||
      "";
    const merchantName =
      process.env.NEXT_PUBLIC_BAKONG_MERCHANT_NAME ||
      process.env.BAKONG_MERCHANT_NAME ||
      "Clothes Apparel Co";

    return buildBakongKhqr({
      accountId: accountId || "clothes@abaa",
      merchantName,
      merchantCity: "Phnom Penh",
      amount: amountUsd,
      currency: "USD",
      billNumber: orderNumber,
    }).qr;
  }, [currentPayload, amountUsd, orderNumber]);

  useEffect(() => {
    if (!isOpen) return;
    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      setSecondsRemaining(computeSecondsRemaining(expiresAt, 900));
      setVerifyError(null);
      setProviderWarning(null);
      setVerificationState(null);
      setLiveMerchantName(merchantName);
    });
    return () => {
      cancelled = true;
    };
  }, [isOpen, expiresAt, merchantName]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen || isPaid || isExpired) return;

    const timer = setInterval(() => {
      setSecondsRemaining((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);

    return () => clearInterval(timer);
  }, [isOpen, isPaid, isExpired]);

  useEffect(() => {
    if (!isOpen || !paymentId || isPaid || isExpired || isRateLimited) return;

    const poll = async () => {
      try {
        const result = await checkPaymentStatus(paymentId, orderToken);
        if (result.merchant_name) {
          setLiveMerchantName(result.merchant_name);
        }
        if (result.verification_state) {
          setVerificationState(result.verification_state);
          if (
            result.verification_state === "provider_auth_error" ||
            result.verification_state === "provider_rate_limited" ||
            result.verification_state === "provider_unavailable" ||
            result.verification_state === "order_sync_error"
          ) {
            setProviderWarning(
              result.verification_message ||
                "Automatic Bakong verification is temporarily unavailable. Click 'Check Payment Status' or contact support with your order reference."
            );
          } else {
            setProviderWarning(null);
          }
          if (result.verification_state === "provider_rate_limited" && pollIntervalRef.current) {
            clearInterval(pollIntervalRef.current);
          }
        }
        if (result.status === "COMPLETED") {
          setIsPaid(true);
          setProviderWarning(null);
          if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
          setTimeout(() => {
            onSuccessRef.current(orderNumber);
          }, 1200);
        } else if (result.status === "EXPIRED" || result.is_expired) {
          setSecondsRemaining(0);
          if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
        }
      } catch {
        // Keep polling on transient network failures without interrupting checkout.
      }
    };

    poll();
    pollIntervalRef.current = setInterval(poll, 3000);

    return () => {
      if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    };
  }, [isOpen, paymentId, isPaid, isExpired, isRateLimited, orderNumber, orderToken]);

  if (!isOpen) return null;

  const minutes = Math.floor(secondsRemaining / 60);
  const seconds = secondsRemaining % 60;
  const timeFormatted = `${minutes.toString().padStart(2, "0")}:${seconds.toString().padStart(2, "0")}`;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="fixed inset-0 bg-ink/70 backdrop-blur-sm transition-opacity"
        onClick={onClose}
        aria-hidden="true"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="khqr-modal-title"
        className="relative z-10 w-full max-w-sm overflow-hidden border border-border bg-paper p-6 shadow-2xl animate-in fade-in zoom-in-95 duration-200 text-center max-h-[92vh] overflow-y-auto"
      >
        <div className="flex items-center justify-between border-b border-border pb-3">
          <div className="flex items-center gap-2">
            <span className="bg-ctrl-red text-paper font-bold text-[10px] px-2 py-0.5 tracking-wider uppercase">
              KHQR
            </span>
            <span id="khqr-modal-title" className="type-label text-xs uppercase tracking-widest text-ink font-semibold">
              Bakong Dynamic QR
            </span>
          </div>
          <button
            onClick={onClose}
            className="min-h-[44px] min-w-[44px] flex items-center justify-center text-ink-soft hover:text-ink text-sm cursor-pointer p-1"
            aria-label="Close modal"
          >
            ✕
          </button>
        </div>

        {isPaid ? (
          <div className="py-12 space-y-4">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-forest text-paper text-2xl font-bold animate-bounce">
              ✓
            </div>
            <h3 className="type-display text-xl font-bold text-ink">Payment Confirmed!</h3>
            <p className="text-xs text-ink-soft">
              Settled via NBC Bakong Network. Generating official receipt...
            </p>
          </div>
        ) : (
          <div className="mt-4 space-y-4">
            <div className="py-1">
              <BakongKhqrCard
                payload={activePayload}
                merchantName={resolvedMerchantName}
                amount={amountUsd}
                amountKhr={amountKhr}
                currency="USD"
                size={210}
                className="shadow-md"
              />
            </div>

            <div className="text-[11px] text-ink-soft">
              Order Ref: <span className="font-bold text-ink tabular-nums">{orderNumber}</span>
            </div>

            <div className="space-y-2 text-xs">
              {providerWarning && (
                <div
                  role="status"
                  className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-[11px] font-medium text-amber-900"
                >
                  {providerWarning}
                </div>
              )}

              {verifyError && (
                <div
                  role="alert"
                  className="rounded border border-ctrl-red/40 bg-ctrl-red/10 px-3 py-2 text-[11px] font-medium text-ctrl-red"
                >
                  {verifyError}
                </div>
              )}

              {secondsRemaining > 0 ? (
                <>
                  <div className="flex items-center justify-center gap-2 text-ink">
                    <span className="h-2 w-2 rounded-full bg-ctrl-red animate-ping" />
                    <span className="font-bold tabular-nums">Awaiting Scan: {timeFormatted}</span>
                  </div>
                  <p className="text-[11px] text-ink-soft leading-tight">
                    Scan with <strong>ABA Mobile</strong>, <strong>Wing</strong>, <strong>ACLEDA</strong>, or any Bakong app.
                  </p>

                  {isDemoMode ? (
                    <div className="pt-2">
                      <button
                        type="button"
                        disabled={isSimulating}
                        onClick={handleSimulatePayment}
                        className="w-full py-2.5 px-3 bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white font-semibold text-xs uppercase tracking-wider rounded transition-all cursor-pointer flex items-center justify-center gap-1.5 shadow-xs"
                      >
                        {isSimulating ? (
                          <span>Simulating NBC Clearing...</span>
                        ) : (
                          <>
                            <span>✓</span>
                            <span>Simulate Bakong Pay (Test Mode)</span>
                          </>
                        )}
                      </button>
                    </div>
                  ) : (
                    <div className="pt-2">
                      <button
                        type="button"
                        disabled={isCheckingNow}
                        onClick={handleManualCheck}
                        className="w-full py-2.5 px-3 border border-ink bg-ink hover:bg-ink-soft disabled:opacity-50 text-paper font-semibold text-xs uppercase tracking-wider rounded transition-all cursor-pointer flex items-center justify-center gap-1.5 shadow-xs"
                      >
                        {isCheckingNow ? (
                          <span>Checking with NBC Bakong...</span>
                        ) : (
                          <span>I&apos;ve Paid — Check Payment Status</span>
                        )}
                      </button>
                    </div>
                  )}
                </>
              ) : (
                <div className="rounded border border-amber-300 bg-amber-50 p-2.5 text-amber-900">
                  <p className="font-bold">QR Code Expired</p>
                  <p className="text-[11px] mt-0.5">
                    This Bakong KHQR payment session has expired. Generate a fresh QR to continue.
                  </p>
                  <button
                    type="button"
                    disabled={isRefreshing}
                    onClick={handleRefreshQr}
                    className="mt-2 px-3 py-1.5 bg-ink text-paper text-xs font-medium uppercase tracking-wider cursor-pointer hover:bg-ink-soft disabled:opacity-50 transition-colors"
                  >
                    {isRefreshing ? "Generating Fresh QR..." : "Refresh Payment QR"}
                  </button>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
