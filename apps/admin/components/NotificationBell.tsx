"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import Link from "next/link";
import { Bell, CheckCheck, ShoppingBag } from "lucide-react";
import {
  AdminNotification,
  fetchAdminNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "@/lib/api/notificationsApi";

const POLL_INTERVAL_MS = 20_000;

function formatRelativeTime(isoDate: string): string {
  const diffSec = Math.max(0, Math.floor((Date.now() - new Date(isoDate).getTime()) / 1000));
  if (diffSec < 60) return "Just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return `${Math.floor(diffHr / 24)}d ago`;
}

function getEventBadge(eventType?: string): { label: string; className: string } {
  switch ((eventType || "").toUpperCase()) {
    case "ORDER_PAID":
      return { label: "KHQR Paid", className: "bg-emerald-100 text-emerald-800" };
    case "NEW_ORDER_COD":
      return { label: "COD", className: "bg-amber-100 text-amber-800" };
    default:
      return { label: "New Order", className: "bg-sky-100 text-sky-800" };
  }
}

export default function NotificationBell() {
  const [isOpen, setIsOpen] = useState(false);
  const [items, setItems] = useState<AdminNotification[]>([]);
  const [isMarkingAll, setIsMarkingAll] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const loadNotifications = useCallback(async () => {
    try {
      const res = await fetchAdminNotifications(false);
      setItems(res.results || []);
      setLoadError(null);
    } catch {
      setLoadError("Unable to refresh alerts.");
    }
  }, []);

  useEffect(() => {
    loadNotifications();

    const interval = setInterval(() => {
      if (typeof document === "undefined" || document.visibilityState === "visible") {
        loadNotifications();
      }
    }, POLL_INTERVAL_MS);

    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        loadNotifications();
      }
    };
    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [loadNotifications]);

  useEffect(() => {
    if (!isOpen) return;

    const handleClickOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsOpen(false);
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen]);

  const unreadCount = items.filter((item) => !item.is_read).length;

  const handleItemClick = async (notification: AdminNotification) => {
    setIsOpen(false);
    if (notification.is_read) return;
    setItems((prev) =>
      prev.map((item) => (item.id === notification.id ? { ...item, is_read: true } : item))
    );
    try {
      await markNotificationRead(notification.id);
    } catch {
      // Revert on failure during next poll cycle.
    }
  };

  const handleMarkAllRead = async () => {
    if (unreadCount === 0 || isMarkingAll) return;
    setIsMarkingAll(true);
    try {
      await markAllNotificationsRead();
      setItems((prev) => prev.map((item) => ({ ...item, is_read: true })));
    } finally {
      setIsMarkingAll(false);
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => {
          const nextOpen = !isOpen;
          setIsOpen(nextOpen);
          if (nextOpen) {
            loadNotifications();
          }
        }}
        aria-label="View notifications"
        aria-haspopup="dialog"
        aria-expanded={isOpen}
        className="relative p-2 rounded-xl text-neutral-600 hover:text-neutral-900 hover:bg-neutral-100 transition-colors cursor-pointer"
      >
        <Bell className="w-5 h-5" />
        {unreadCount > 0 && (
          <span
            data-testid="notification-unread-badge"
            className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center ring-2 ring-white tabular-nums"
          >
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </button>

      {isOpen && (
        <div
          role="dialog"
          aria-label="Order notifications"
          className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border border-neutral-200 bg-white shadow-xl z-50 overflow-hidden"
        >
          <div className="flex items-center justify-between px-4 py-3 border-b border-neutral-100 bg-neutral-50/70">
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-neutral-900">
                Order Alerts
              </span>
              {unreadCount > 0 && (
                <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-700">
                  {unreadCount} new
                </span>
              )}
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                disabled={isMarkingAll}
                onClick={handleMarkAllRead}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-neutral-600 hover:text-neutral-900 disabled:opacity-50 cursor-pointer"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                <span>Mark all read</span>
              </button>
            )}
          </div>

          {loadError && (
            <div className="px-4 py-2 text-[11px] text-amber-800 bg-amber-50 border-b border-amber-100">
              {loadError}
            </div>
          )}

          <div className="max-h-96 overflow-y-auto divide-y divide-neutral-100">
            {items.length === 0 ? (
              <div className="px-4 py-10 text-center text-xs text-neutral-500">
                <ShoppingBag className="w-6 h-6 mx-auto mb-2 text-neutral-300" />
                <p className="font-medium text-neutral-700">No new order alerts yet</p>
                <p className="mt-0.5 text-[11px] text-neutral-400">
                  COD and KHQR orders will appear here automatically.
                </p>
              </div>
            ) : (
              items.slice(0, 12).map((notification) => {
                const badge = getEventBadge(notification.event_type);
                const href = notification.order_number
                  ? `/orders/${encodeURIComponent(notification.order_number)}`
                  : "/orders";
                const totalUsd = notification.metadata?.total_usd;
                const customerName = notification.metadata?.customer_name;

                return (
                  <Link
                    key={notification.id}
                    href={href}
                    onClick={() => handleItemClick(notification)}
                    className={`block px-4 py-3 hover:bg-neutral-50 transition-colors ${
                      notification.is_read ? "bg-white" : "bg-rose-50/40"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5">
                          {!notification.is_read && (
                            <span className="h-2 w-2 rounded-full bg-rose-500 shrink-0" />
                          )}
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${badge.className}`}
                          >
                            {badge.label}
                          </span>
                          <span className="font-mono text-xs font-bold text-neutral-900 truncate">
                            {notification.order_number || notification.subject}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-neutral-600 line-clamp-2">
                          {customerName && totalUsd
                            ? `${customerName} · $${Number(totalUsd).toFixed(2)} USD`
                            : notification.message}
                        </p>
                      </div>
                      <span className="text-[10px] text-neutral-400 whitespace-nowrap shrink-0">
                        {formatRelativeTime(notification.created_at)}
                      </span>
                    </div>
                  </Link>
                );
              })
            )}
          </div>

          <div className="border-t border-neutral-100 bg-neutral-50/60 px-4 py-2.5 text-center">
            <Link
              href="/orders"
              onClick={() => setIsOpen(false)}
              className="text-xs font-semibold text-neutral-700 hover:text-neutral-900"
            >
              View All Orders &rarr;
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
