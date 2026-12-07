"use client";

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { RotateCcw, RefreshCw, CheckCircle2, XCircle, PackageCheck } from "lucide-react";
import { AdminReturnRequest } from "@ec/types";
import { fetchAdminReturns, updateAdminReturn } from "@/lib/api/ordersApi";

const STATUS_FILTERS: Array<{ id: string; label: string }> = [
  { id: "ALL", label: "All Requests" },
  { id: "REQUESTED", label: "Requested" },
  { id: "APPROVED", label: "Approved" },
  { id: "RECEIVED", label: "Received" },
  { id: "REFUNDED", label: "Refunded" },
  { id: "REJECTED", label: "Rejected" },
];

export default function AdminReturnsPage() {
  const [returnsList, setReturnsList] = useState<AdminReturnRequest[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [isLoading, setIsLoading] = useState(true);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const loadReturns = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const res = await fetchAdminReturns(statusFilter);
      setReturnsList(res.results || []);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load returns queue."
      );
    } finally {
      setIsLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void loadReturns();
  }, [loadReturns]);

  const handleTransition = async (
    rmaId: string,
    targetStatus: AdminReturnRequest["status"],
    successLabel: string
  ) => {
    setUpdatingId(rmaId);
    setErrorMessage(null);
    try {
      await updateAdminReturn(rmaId, { status: targetStatus });
      setToastMessage(successLabel);
      await loadReturns();
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : `Failed to update RMA to ${targetStatus}.`
      );
    } finally {
      setUpdatingId(null);
    }
  };

  const getBadgeStyle = (s: AdminReturnRequest["status"]) => {
    switch (s) {
      case "REFUNDED":
        return "bg-emerald-50 text-emerald-700 ring-emerald-600/20";
      case "APPROVED":
      case "RECEIVED":
        return "bg-sky-50 text-sky-700 ring-sky-600/20";
      case "REJECTED":
        return "bg-rose-50 text-rose-700 ring-rose-600/20";
      default:
        return "bg-amber-50 text-amber-700 ring-amber-600/20";
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <RotateCcw className="h-5 w-5 text-[#944434]" />
            <h1 className="text-2xl font-bold tracking-tight text-neutral-900">
              Returns &amp; RMA Queue
            </h1>
          </div>
          <p className="mt-1 text-xs text-neutral-500">
            Review customer return requests, confirm hub receipt, restock inventory, and issue KHQR/payment refunds.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadReturns()}
          disabled={isLoading}
          className="inline-flex items-center gap-1.5 rounded-lg bg-neutral-900 px-3.5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-neutral-800 transition cursor-pointer disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
          <span>Sync Queue</span>
        </button>
      </div>

      {errorMessage && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          {errorMessage}
        </div>
      )}
      {toastMessage && (
        <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 font-semibold">
          {toastMessage}
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-neutral-200 pb-3">
        {STATUS_FILTERS.map((f) => (
          <button
            key={f.id}
            type="button"
            onClick={() => setStatusFilter(f.id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
              statusFilter === f.id
                ? "bg-neutral-900 text-white"
                : "bg-white border border-neutral-200 text-neutral-600 hover:text-neutral-900"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {/* Returns Table */}
      <div className="rounded-xl border border-neutral-200 bg-white shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-neutral-200 bg-neutral-50 text-[11px] font-semibold uppercase tracking-wider text-neutral-500">
              <tr>
                <th className="py-3 px-4">Order</th>
                <th className="py-3 px-4">Customer</th>
                <th className="py-3 px-4">Reason</th>
                <th className="py-3 px-4">Refund USD</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {isLoading ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-neutral-400">
                    Loading return requests...
                  </td>
                </tr>
              ) : returnsList.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-neutral-400">
                    No return requests matching this filter.
                  </td>
                </tr>
              ) : (
                returnsList.map((rma) => (
                  <tr key={rma.id} className="hover:bg-neutral-50/70">
                    <td className="py-3 px-4 font-mono font-bold text-neutral-900">
                      <Link href={`/orders/${rma.order_number}`} className="hover:underline">
                        {rma.order_number}
                      </Link>
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-neutral-900">{rma.customer_name}</div>
                      <div className="text-[11px] text-neutral-400">{rma.customer_email}</div>
                    </td>
                    <td className="py-3 px-4 max-w-xs text-neutral-700">{rma.reason}</td>
                    <td className="py-3 px-4 font-mono font-bold text-neutral-900">
                      ${Number(rma.refund_amount_usd || 0).toFixed(2)}
                    </td>
                    <td className="py-3 px-4">
                      <span
                        className={`inline-flex items-center rounded px-2 py-0.5 text-[10px] font-bold ring-1 ${getBadgeStyle(
                          rma.status
                        )}`}
                      >
                        {rma.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                        {rma.status === "REQUESTED" && (
                          <button
                            type="button"
                            disabled={updatingId === rma.id}
                            onClick={() =>
                              void handleTransition(
                                rma.id,
                                "APPROVED",
                                `Approved RMA for ${rma.order_number}.`
                              )
                            }
                            className="inline-flex items-center gap-1 rounded border border-sky-200 bg-sky-50 px-2.5 py-1 text-[11px] font-semibold text-sky-700 hover:bg-sky-100 cursor-pointer disabled:opacity-50"
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            <span>Approve</span>
                          </button>
                        )}
                        {(rma.status === "REQUESTED" || rma.status === "APPROVED") && (
                          <button
                            type="button"
                            disabled={updatingId === rma.id}
                            onClick={() =>
                              void handleTransition(
                                rma.id,
                                "RECEIVED",
                                `Marked returned parcel received for ${rma.order_number}.`
                              )
                            }
                            className="inline-flex items-center gap-1 rounded border border-neutral-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-neutral-700 hover:bg-neutral-50 cursor-pointer disabled:opacity-50"
                          >
                            <PackageCheck className="h-3 w-3" />
                            <span>Mark Received</span>
                          </button>
                        )}
                        {rma.status !== "REFUNDED" && rma.status !== "REJECTED" && (
                          <>
                            <button
                              type="button"
                              disabled={updatingId === rma.id}
                              onClick={() =>
                                void handleTransition(
                                  rma.id,
                                  "REFUNDED",
                                  `Refunded and restocked ${rma.order_number}.`
                                )
                              }
                              className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700 cursor-pointer disabled:opacity-50"
                            >
                              <span>Issue Refund &amp; Restock</span>
                            </button>
                            <button
                              type="button"
                              disabled={updatingId === rma.id}
                              onClick={() =>
                                void handleTransition(
                                  rma.id,
                                  "REJECTED",
                                  `Rejected RMA for ${rma.order_number}.`
                                )
                              }
                              className="inline-flex items-center gap-1 rounded border border-rose-200 bg-rose-50 px-2.5 py-1 text-[11px] font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer disabled:opacity-50"
                            >
                              <XCircle className="h-3 w-3" />
                              <span>Reject</span>
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
