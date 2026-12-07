"use client";

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import Image from "next/image";
import { Order } from "@/types";
import { getOrders } from "@/lib/orders";
import {
  fetchCustomerOrders,
  fetchOrCreateOrderPayment,
  cancelCustomerOrder,
  requestOrderReturn,
} from "@/lib/api";
import { toKhr } from "@/lib/cambodiaLocations";
import KhqrModal from "@/components/KhqrModal";

export default function OrderHistoryTab() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [khqrError, setKhqrError] = useState<string | null>(null);
  const [resumingOrderId, setResumingOrderId] = useState<string | null>(null);
  const [cancelTargetOrder, setCancelTargetOrder] = useState<Order | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [returnTargetOrder, setReturnTargetOrder] = useState<Order | null>(null);
  const [returnReason, setReturnReason] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [isActionSubmitting, setIsActionSubmitting] = useState(false);
  const [khqrModalState, setKhqrModalState] = useState<{
    isOpen: boolean;
    paymentId: string;
    orderNumber: string;
    orderToken?: string;
    payload: string;
    expiresAt?: string;
    amountUsd: number;
    amountKhr: number;
  }>({
    isOpen: false,
    paymentId: "",
    orderNumber: "",
    orderToken: undefined,
    payload: "",
    expiresAt: undefined,
    amountUsd: 0,
    amountKhr: 0,
  });

  const loadOrders = useCallback(async () => {
    setIsLoading(true);
    try {
      const backendOrders = await fetchCustomerOrders();
      if (backendOrders && backendOrders.length > 0) {
        setOrders(backendOrders);
        setIsLoading(false);
        return;
      }
    } catch (e) {
      console.warn("Backend orders fetch error, falling back to local:", e);
    }

    const localOrders = getOrders();
    setOrders(localOrders || []);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    queueMicrotask(() => {
      void loadOrders();
    });
  }, [loadOrders]);

  useEffect(() => {
    if (!cancelTargetOrder && !returnTargetOrder) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setCancelTargetOrder(null);
        setReturnTargetOrder(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [cancelTargetOrder, returnTargetOrder]);

  const handleConfirmCancel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cancelTargetOrder) return;
    setActionError(null);
    setActionSuccess(null);
    setIsActionSubmitting(true);
    try {
      await cancelCustomerOrder(
        cancelTargetOrder.id,
        cancelReason.trim(),
        cancelTargetOrder.guestAccessToken
      );
      setActionSuccess(`Order ${cancelTargetOrder.id} has been cancelled.`);
      setCancelTargetOrder(null);
      setCancelReason("");
      await loadOrders();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Unable to cancel order.");
    } finally {
      setIsActionSubmitting(false);
    }
  };

  const handleConfirmReturn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!returnTargetOrder) return;
    setActionError(null);
    setActionSuccess(null);
    setIsActionSubmitting(true);
    try {
      await requestOrderReturn(
        returnTargetOrder.id,
        returnReason.trim(),
        returnTargetOrder.guestAccessToken
      );
      setActionSuccess(`Return request submitted for order ${returnTargetOrder.id}.`);
      setReturnTargetOrder(null);
      setReturnReason("");
      await loadOrders();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Unable to submit return request.");
    } finally {
      setIsActionSubmitting(false);
    }
  };

  const handleResumeKhqr = async (order: Order) => {
    if (!order.backendId) {
      setKhqrError(`Unable to resume payment for ${order.id}: missing backend order ID.`);
      return;
    }
    setKhqrError(null);
    setResumingOrderId(order.id);
    try {
      const payment = await fetchOrCreateOrderPayment(
        order.backendId,
        order.id,
        order.total,
        order.totalKhr,
        order.guestAccessToken
      );
      setKhqrModalState({
        isOpen: true,
        paymentId: payment.id,
        orderNumber: order.id,
        orderToken: order.guestAccessToken,
        payload: payment.khqr_payload,
        expiresAt: payment.expires_at,
        amountUsd: parseFloat(String(payment.amount_usd || order.total)),
        amountKhr: payment.amount_khr || order.totalKhr || Math.round(order.total * 4100),
      });
    } catch (err) {
      setKhqrError(
        err instanceof Error ? err.message : "Unable to load KHQR payment session."
      );
    } finally {
      setResumingOrderId(null);
    }
  };

  const getStatusBadge = (status?: string) => {
    switch (status?.toLowerCase()) {
      case "delivered":
        return (
          <span className="inline-flex items-center gap-1 bg-sage/10 text-sage border border-sage/30 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider">
            <span className="h-1.5 w-1.5 rounded-full bg-sage"></span>
            Delivered
          </span>
        );
      case "shipped":
      case "out_for_delivery":
        return (
          <span className="inline-flex items-center gap-1 bg-ctrl-red/10 text-ctrl-red border border-ctrl-red/30 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider">
            <span className="h-1.5 w-1.5 rounded-full bg-ctrl-red animate-pulse"></span>
            Out for Delivery
          </span>
        );
      case "processing":
      case "confirmed":
        return (
          <span className="inline-flex items-center gap-1 bg-ink/10 text-ink border border-ink/30 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider">
            <span className="h-1.5 w-1.5 rounded-full bg-ink"></span>
            Processing
          </span>
        );
      case "cancelled":
        return (
          <span className="inline-flex items-center gap-1 bg-surface text-ink-soft border border-border-strong px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider">
            Cancelled
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 bg-surface text-ink-soft border border-border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider">
            Pending
          </span>
        );
    }
  };

  const getPaymentBadge = (paymentMethod?: string, paymentStatus?: string) => {
    const upperStatus = (paymentStatus || "").toUpperCase();
    if (upperStatus === "REFUNDED") {
      return (
        <span className="inline-flex items-center gap-1 border border-border-strong bg-surface px-2 py-0.5 text-[10px] font-medium text-ink">
          <span>Refunded</span>
        </span>
      );
    }
    const isPaid = upperStatus === "PAID";
    if (paymentMethod === "khqr") {
      return (
        <span className="inline-flex items-center gap-1 border border-ctrl-red/40 bg-ctrl-red/5 px-2 py-0.5 text-[10px] font-medium text-ctrl-red">
          <span className="font-semibold">KHQR</span>
          <span>{isPaid ? "Paid" : "Awaiting Payment"}</span>
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 border border-border bg-surface px-2 py-0.5 text-[10px] font-medium text-ink-soft">
        <span>COD</span>
        <span>{isPaid ? "Paid" : "(Cash on Delivery)"}</span>
      </span>
    );
  };

  const formatDate = (dateStr: string) => {
    try {
      const date = new Date(dateStr);
      return date.toLocaleDateString("en-US", {
        year: "numeric",
        month: "short",
        day: "numeric",
      });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="space-y-6">
      {/* Tab Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-border pb-4">
        <div>
          <h1 className="font-heading text-lg sm:text-xl font-semibold text-ink">
            Order History
          </h1>
          <p className="text-xs text-ink-soft mt-0.5">
            Review past orders, track live Cambodia courier dispatch, and access official invoices.
          </p>
        </div>

        <Link
          href="/catalog"
          className="self-start sm:self-auto inline-flex items-center gap-1.5 border border-border bg-paper text-ink px-3 py-1.5 text-xs font-medium hover:border-ink hover:bg-surface transition-colors"
        >
          <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
          </svg>
          <span>Continue Shopping</span>
        </Link>
      </div>

      {/* Orders List */}
      {isLoading ? (
        <div className="space-y-4">
          {[1, 2].map((n) => (
            <div key={n} className="border border-border bg-paper p-6 animate-pulse space-y-4">
              <div className="h-4 bg-surface rounded w-1/3" />
              <div className="h-12 bg-surface/60 rounded" />
              <div className="h-4 bg-surface rounded w-1/4" />
            </div>
          ))}
        </div>
      ) : orders.length === 0 ? (
        <div className="border border-border bg-paper p-12 text-center shadow-xs">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-surface text-ink-soft mb-3">
            <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
            </svg>
          </div>
          <h3 className="font-heading text-sm font-semibold text-ink">No orders yet</h3>
          <p className="text-xs text-ink-soft max-w-sm mx-auto mt-1 mb-5">
            When you purchase items from our curated collections, your receipts and tracking will appear here.
          </p>
          <Link
            href="/catalog"
            className="inline-flex items-center gap-2 border border-ink bg-ink text-paper px-4 py-2 text-xs font-medium hover:bg-charcoal transition-colors"
          >
            Explore Catalog
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => (
            <div
              key={order.id}
              className="border border-border bg-paper shadow-xs overflow-hidden transition-all hover:border-border-strong"
            >
              {/* Card Header */}
              <div className="border-b border-border bg-surface/40 px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="flex items-center gap-3">
                  <div>
                    <span className="text-[10px] uppercase font-semibold tracking-wider text-ink-soft block">
                      Order Reference
                    </span>
                    <span className="font-mono font-semibold text-ink">
                      {order.id}
                    </span>
                  </div>
                  <span className="text-border-strong">·</span>
                  <div>
                    <span className="text-[10px] uppercase font-semibold tracking-wider text-ink-soft block">
                      Date Placed
                    </span>
                    <span className="text-ink">{formatDate(order.createdAt)}</span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  {getPaymentBadge(order.customer?.paymentMethod, order.paymentStatus)}
                  {getStatusBadge(order.status)}
                </div>
              </div>

              {/* Items List */}
              <div className="p-4 sm:p-6 divide-y divide-border/60">
                {order.items.map((item, idx) => (
                  <div
                    key={`${order.id}-${item.productId}-${idx}`}
                    className="py-3 first:pt-0 last:pb-0 flex items-center justify-between gap-4"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="relative h-14 w-12 shrink-0 bg-surface border border-border overflow-hidden">
                        {item.thumbnail ? (
                          <Image
                            src={item.thumbnail}
                            alt={item.title}
                            fill
                            className="object-cover"
                            sizes="48px"
                          />
                        ) : (
                          <div className="flex h-full w-full items-center justify-center text-[10px] text-ink-soft">
                            Item
                          </div>
                        )}
                      </div>

                      <div className="min-w-0 flex-1">
                        <h4 className="font-medium text-xs text-ink truncate">
                          {item.title}
                        </h4>
                        <p className="text-[11px] text-ink-soft mt-0.5">
                          {item.selectedSize && `Size: ${item.selectedSize}`}
                          {item.selectedSize && item.selectedColor && " · "}
                          {item.selectedColor && `Color: ${item.selectedColor}`}
                          {" · "}
                          <span>Qty: {item.quantity}</span>
                        </p>
                      </div>
                    </div>

                    <div className="text-right shrink-0">
                      <p className="text-xs font-semibold text-ink font-mono">
                        ${(item.price * item.quantity).toFixed(2)}
                      </p>
                      <p className="text-[10px] text-ink-soft font-mono">
                        {toKhr(item.price * item.quantity)}
                      </p>
                    </div>
                  </div>
                ))}
              </div>

              {/* Card Footer */}
              <div className="border-t border-border bg-paper px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="flex items-center gap-2">
                  <span className="text-ink-soft">Total:</span>
                  <span className="font-heading font-semibold text-sm text-ink font-mono">
                    ${order.total.toFixed(2)} USD
                  </span>
                  <span className="text-[11px] text-ink-soft font-mono">
                    ({toKhr(order.total)})
                  </span>
                </div>

                    <div className="flex flex-wrap items-center gap-2.5">
                  {order.customer?.paymentMethod === "khqr" &&
                    (order.paymentStatus || "").toUpperCase() !== "PAID" &&
                    (order.paymentStatus || "").toUpperCase() !== "REFUNDED" &&
                    (order.status || "").toLowerCase() !== "cancelled" &&
                    order.backendId && (
                      <button
                        type="button"
                        disabled={resumingOrderId === order.id}
                        onClick={() => handleResumeKhqr(order)}
                        className="border border-ctrl-red bg-ctrl-red text-paper px-3 py-1.5 text-xs font-semibold hover:opacity-90 transition-opacity cursor-pointer disabled:opacity-50"
                      >
                        {resumingOrderId === order.id ? "Loading QR..." : "Resume KHQR Payment"}
                      </button>
                    )}

                  {["pending", "confirmed", "processing"].includes(
                    (order.status || "").toLowerCase()
                  ) && (
                    <button
                      type="button"
                      onClick={() => {
                        setActionError(null);
                        setCancelReason("");
                        setCancelTargetOrder(order);
                      }}
                      className="border border-ctrl-red/40 bg-paper text-ctrl-red px-3 py-1.5 text-xs font-medium hover:bg-ctrl-red/10 transition-colors cursor-pointer"
                    >
                      Cancel Order
                    </button>
                  )}

                  {(order.status || "").toLowerCase() === "delivered" && (
                    <button
                      type="button"
                      onClick={() => {
                        setActionError(null);
                        setReturnReason("");
                        setReturnTargetOrder(order);
                      }}
                      className="border border-border-strong bg-paper text-ink px-3 py-1.5 text-xs font-medium hover:border-ink transition-colors cursor-pointer"
                    >
                      Request Return
                    </button>
                  )}

                  <Link
                    href={`/tracking/${order.trackingNumber || order.id}`}
                    className="border border-border bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:border-ink hover:bg-paper transition-colors inline-flex items-center gap-1.5 cursor-pointer shadow-2xs"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5 text-ctrl-red" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                      <path strokeLinecap="round" strokeLinejoin="round" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                    </svg>
                    <span>Track Delivery</span>
                  </Link>

                  <Link
                    href={`/invoice/${order.id}`}
                    className="border border-ink bg-ink text-paper px-3.5 py-1.5 text-xs font-medium hover:bg-charcoal transition-colors inline-flex items-center gap-1.5"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                    <span>View Invoice</span>
                  </Link>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {khqrError && (
        <div role="alert" className="border border-ctrl-red/40 bg-ctrl-red/10 px-4 py-3 text-xs text-ctrl-red">
          {khqrError}
        </div>
      )}

      {actionError && (
        <div role="alert" className="border border-ctrl-red/40 bg-ctrl-red/10 px-4 py-3 text-xs text-ctrl-red">
          {actionError}
        </div>
      )}

      {actionSuccess && (
        <div role="status" className="border border-sage/40 bg-sage/10 px-4 py-3 text-xs text-sage font-medium">
          {actionSuccess}
        </div>
      )}

      {cancelTargetOrder && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="cancel-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4"
        >
          <div className="w-full max-w-md border border-border bg-paper p-6 shadow-xl space-y-4">
            <h2 id="cancel-modal-title" className="font-heading text-base font-semibold text-ink">
              Cancel Order {cancelTargetOrder.id}
            </h2>
            <p className="text-xs text-ink-soft">
              Cancelling this order releases reserved inventory and initiates a refund if paid.
            </p>
            <form onSubmit={handleConfirmCancel} className="space-y-4">
              <div>
                <label htmlFor="cancel-reason" className="block text-[11px] font-semibold uppercase tracking-wider text-ink-soft mb-1">
                  Cancellation Reason
                </label>
                <input
                  id="cancel-reason"
                  type="text"
                  value={cancelReason}
                  onChange={(e) => setCancelReason(e.target.value)}
                  placeholder="Optional reason for cancellation"
                  className="w-full border border-border bg-canvas px-3 py-2 text-xs text-ink focus:border-ink focus:outline-hidden"
                />
              </div>
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setCancelTargetOrder(null)}
                  className="border border-border bg-paper px-3.5 py-2 text-xs text-ink hover:border-ink cursor-pointer"
                >
                  Keep Order
                </button>
                <button
                  type="submit"
                  disabled={isActionSubmitting}
                  className="bg-ctrl-red text-paper px-4 py-2 text-xs font-semibold hover:opacity-90 cursor-pointer disabled:opacity-50"
                >
                  {isActionSubmitting ? "Cancelling..." : "Confirm Cancellation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {returnTargetOrder && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="return-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4"
        >
          <div className="w-full max-w-md border border-border bg-paper p-6 shadow-xl space-y-4">
            <h2 id="return-modal-title" className="font-heading text-base font-semibold text-ink">
              Request Return for {returnTargetOrder.id}
            </h2>
            <p className="text-xs text-ink-soft">
              Submit your return or exchange reason within 7 days of Cambodia delivery.
            </p>
            <form onSubmit={handleConfirmReturn} className="space-y-4">
              <div>
                <label htmlFor="return-reason" className="block text-[11px] font-semibold uppercase tracking-wider text-ink-soft mb-1">
                  Return Reason
                </label>
                <textarea
                  id="return-reason"
                  required
                  rows={3}
                  value={returnReason}
                  onChange={(e) => setReturnReason(e.target.value)}
                  placeholder="Describe sizing issue or item concern..."
                  className="w-full border border-border bg-canvas px-3 py-2 text-xs text-ink focus:border-ink focus:outline-hidden"
                />
              </div>
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setReturnTargetOrder(null)}
                  className="border border-border bg-paper px-3.5 py-2 text-xs text-ink hover:border-ink cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isActionSubmitting}
                  className="bg-ink text-paper px-4 py-2 text-xs font-semibold hover:bg-charcoal cursor-pointer disabled:opacity-50"
                >
                  {isActionSubmitting ? "Submitting..." : "Submit Return Request"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <KhqrModal
        key={khqrModalState.paymentId || "history-khqr-modal"}
        isOpen={khqrModalState.isOpen}
        onClose={() => setKhqrModalState((prev) => ({ ...prev, isOpen: false }))}
        onSuccess={() => {
          setKhqrModalState((prev) => ({ ...prev, isOpen: false }));
          void loadOrders();
        }}
        paymentId={khqrModalState.paymentId}
        orderNumber={khqrModalState.orderNumber}
        orderToken={khqrModalState.orderToken}
        khqrPayload={khqrModalState.payload}
        expiresAt={khqrModalState.expiresAt}
        amountUsd={khqrModalState.amountUsd}
        amountKhr={khqrModalState.amountKhr}
      />
    </div>
  );
}
