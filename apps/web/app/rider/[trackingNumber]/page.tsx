"use client";

import { useEffect, useState, useRef, useCallback, use } from "react";
import Link from "next/link";
import { DeliveryShipment } from "@/types";
import { fetchDeliveryTracking, updateRiderLocation, updateRiderStatus } from "@/lib/api";

interface RiderTrackingProps {
  params: Promise<{ trackingNumber: string }>;
}

export default function RiderTrackingPage({ params }: RiderTrackingProps) {
  const resolvedParams = use(params);
  const trackingNumber = decodeURIComponent(resolvedParams.trackingNumber);

  const [shipment, setShipment] = useState<DeliveryShipment | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isTracking, setIsTracking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [position, setPosition] = useState<{
    latitude: number;
    longitude: number;
    heading: number | null;
    speed: number | null;
  } | null>(null);

  const [lastUpdate, setLastUpdate] = useState<string | null>(null);
  const [updateCount, setUpdateCount] = useState(0);
  const [deliveryOtp, setDeliveryOtp] = useState("");
  const [proofPhotoUrl, setProofPhotoUrl] = useState("");
  const [failureReason, setFailureReason] = useState("");
  const [podError, setPodError] = useState<string | null>(null);
  const [podSuccess, setPodSuccess] = useState<string | null>(null);
  const [isSubmittingPod, setIsSubmittingPod] = useState(false);

  const watchRef = useRef<number | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const positionRef = useRef(position);

  const getRiderToken = () =>
    typeof window !== "undefined"
      ? new URLSearchParams(window.location.search).get("token") || undefined
      : undefined;

  useEffect(() => {
    positionRef.current = position;
  }, [position]);

  // Load initial shipment
  useEffect(() => {
    let isMounted = true;
    async function init() {
      try {
        const riderToken = getRiderToken();
        const data = await fetchDeliveryTracking(trackingNumber, riderToken);
        if (data && isMounted) {
          setShipment(data);
          if (data.currentLat && data.currentLng) {
            setPosition({
              latitude: data.currentLat,
              longitude: data.currentLng,
              heading: data.heading || null,
              speed: data.speed || null,
            });
          }
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    }
    init();
    return () => {
      isMounted = false;
    };
  }, [trackingNumber]);

  // Transmit location to Order Service
  const sendLocation = useCallback(async () => {
    const pos = positionRef.current;
    if (!pos) return;

    const riderToken =
      typeof window !== "undefined"
        ? new URLSearchParams(window.location.search).get("token") || undefined
        : undefined;

    const ok = await updateRiderLocation(
      trackingNumber,
      {
        latitude: pos.latitude,
        longitude: pos.longitude,
        heading: pos.heading,
        speed: pos.speed,
      },
      riderToken
    );

    if (ok) {
      setUpdateCount((c) => c + 1);
      setLastUpdate(new Date().toLocaleTimeString());
    }
  }, [trackingNumber]);

  const stopTracking = useCallback(() => {
    if (watchRef.current !== null) {
      navigator.geolocation.clearWatch(watchRef.current);
      watchRef.current = null;
    }
    if (intervalRef.current !== null) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    setIsTracking(false);
  }, []);

  const startTracking = useCallback(() => {
    if (isTracking) return;
    setError(null);

    if (!navigator.geolocation) {
      setError("Geolocation is not supported by your mobile browser.");
      return;
    }

    const id = navigator.geolocation.watchPosition(
      (pos) => {
        const p = {
          latitude: pos.coords.latitude,
          longitude: pos.coords.longitude,
          heading: pos.coords.heading,
          speed: pos.coords.speed ? Math.round(pos.coords.speed * 3.6) : null, // Convert m/s to km/h
        };
        setPosition(p);
        positionRef.current = p;
      },
      (err) => {
        setError(`GPS error: ${err.message}`);
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0,
      }
    );

    watchRef.current = id;
    setIsTracking(true);

    // Immediately send and schedule periodic sync
    sendLocation();
    intervalRef.current = setInterval(() => {
      sendLocation();
    }, 5000);
  }, [isTracking, sendLocation]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopTracking();
    };
  }, [stopTracking]);

  const handleCompleteDelivery = async (e: React.FormEvent) => {
    e.preventDefault();
    setPodError(null);
    setPodSuccess(null);
    setIsSubmittingPod(true);
    const res = await updateRiderStatus(
      trackingNumber,
      {
        status: "DELIVERED",
        delivery_otp: deliveryOtp.trim() || undefined,
        proof_photo_url: proofPhotoUrl.trim() || undefined,
      },
      getRiderToken()
    );
    setIsSubmittingPod(false);
    if (!res.ok) {
      setPodError(res.error || "Unable to complete delivery.");
      return;
    }
    if (res.shipment) setShipment(res.shipment);
    setPodSuccess("Delivery marked COMPLETED and synced to order.");
  };

  const handleFailedAttempt = async () => {
    setPodError(null);
    setPodSuccess(null);
    setIsSubmittingPod(true);
    const res = await updateRiderStatus(
      trackingNumber,
      {
        status: "FAILED_ATTEMPT",
        failure_reason: failureReason.trim(),
      },
      getRiderToken()
    );
    setIsSubmittingPod(false);
    if (!res.ok) {
      setPodError(res.error || "Unable to log failed delivery attempt.");
      return;
    }
    if (res.shipment) setShipment(res.shipment);
    setPodSuccess("Failed delivery attempt recorded.");
  };

  if (isLoading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center p-4">
        <div className="flex flex-col items-center gap-2 text-ink-soft">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-ink border-t-transparent" />
          <p className="text-xs uppercase tracking-wider">Loading Courier Dispatch...</p>
        </div>
      </div>
    );
  }

  if (!shipment) {
    return (
      <div className="mx-auto max-w-md p-6 text-center">
        <p className="text-sm text-ctrl-red">Shipment record not found.</p>
        <Link href="/" className="mt-4 inline-block text-xs text-ink underline">
          Return Home
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md px-4 py-8">
      {/* Header */}
      <div className="border border-border bg-paper p-5 shadow-sm text-center">
        <div className="flex items-center justify-center gap-2 text-xs font-bold uppercase tracking-wider text-ink mb-1">
          <span>🏍️ Clothes Rider Dispatch</span>
        </div>
        <p className="text-sm font-bold text-ink tabular-nums">{shipment.trackingNumber}</p>
        <p className="text-xs text-ink-soft mt-0.5">Order Ref: {shipment.orderNumber}</p>
      </div>

      {/* Recipient Details Card */}
      <div className="mt-4 border border-border bg-paper p-5 space-y-3">
        <span className="type-label text-[10px] uppercase tracking-wider text-ink-soft block">
          Customer &amp; Dropoff Location
        </span>
        <div>
          <p className="text-sm font-bold text-ink">{shipment.recipientName}</p>
          <p className="text-xs text-ink-soft leading-relaxed mt-0.5">
            {shipment.destinationAddress || shipment.destinationCity}
          </p>
        </div>
        {shipment.recipientPhone ? (
          <div className="pt-2 border-t border-border flex items-center justify-between">
            <a
              href={`tel:${shipment.recipientPhone.replace(/\s+/g, "")}`}
              className="type-label inline-flex items-center gap-1.5 bg-sage text-paper hover:opacity-90 px-4 py-2 text-xs uppercase tracking-wider font-semibold rounded-sm shadow-xs transition-opacity"
            >
              <span>📞 Call Recipient ({shipment.recipientPhone})</span>
            </a>
          </div>
        ) : (
          <p className="pt-2 border-t border-border text-xs text-ink-soft">
            Open with your dispatched rider link token to view customer phone contact.
          </p>
        )}
      </div>

      {/* GPS Streaming Control Card */}
      <div className="mt-4 border border-border bg-paper p-5 space-y-4">
        <div className="flex items-center justify-between">
          <span className="type-label text-xs uppercase tracking-wider font-semibold text-ink">
            Live GPS Telemetry
          </span>
          <span
            className={`flex items-center gap-1.5 text-[11px] font-semibold uppercase ${
              isTracking ? "text-forest" : "text-ink-soft"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                isTracking ? "bg-forest animate-ping" : "bg-ink-soft"
              }`}
            />
            {isTracking ? "Streaming Live" : "Stopped"}
          </span>
        </div>

        {error && <p className="text-xs text-ctrl-red bg-ctrl-red/10 p-2.5 rounded">{error}</p>}

        <div className="grid grid-cols-2 gap-3 text-xs bg-canvas/40 p-3 rounded tabular-nums">
          <div>
            <span className="text-[10px] uppercase text-ink-soft block">Latitude</span>
            <span className="font-semibold text-ink">
              {position ? position.latitude.toFixed(6) : "--"}
            </span>
          </div>
          <div>
            <span className="text-[10px] uppercase text-ink-soft block">Longitude</span>
            <span className="font-semibold text-ink">
              {position ? position.longitude.toFixed(6) : "--"}
            </span>
          </div>
          <div>
            <span className="text-[10px] uppercase text-ink-soft block">Speed</span>
            <span className="font-semibold text-ink">
              {position?.speed !== null && position?.speed !== undefined
                ? `${position.speed} km/h`
                : "0 km/h"}
            </span>
          </div>
          <div>
            <span className="text-[10px] uppercase text-ink-soft block">Updates Sent</span>
            <span className="font-semibold text-ink">{updateCount} pings</span>
          </div>
        </div>

        {lastUpdate && (
          <p className="text-[10px] text-ink-soft text-right tabular-nums">
            Last synced to server: {lastUpdate}
          </p>
        )}

        <div className="pt-2">
          {!isTracking ? (
            <button
              type="button"
              onClick={startTracking}
              className="type-label w-full bg-ink px-4 py-3.5 text-xs uppercase tracking-widest text-paper hover:bg-ink-soft transition-colors font-bold shadow-sm cursor-pointer"
            >
              Start GPS Delivery Route &rarr;
            </button>
          ) : (
            <button
              type="button"
              onClick={stopTracking}
              className="type-label w-full border border-ctrl-red bg-paper px-4 py-3 text-xs uppercase tracking-widest text-ctrl-red hover:bg-ctrl-red/10 transition-colors font-semibold cursor-pointer"
            >
              Pause GPS Streaming
            </button>
          )}
        </div>
      </div>

      {/* Proof of Delivery & Handoff Status Card */}
      <div className="mt-4 border border-border bg-paper p-5 space-y-4">
        <div className="flex items-center justify-between">
          <span className="type-label text-xs uppercase tracking-wider font-semibold text-ink">
            Delivery Verification (POD)
          </span>
          <span className="text-[11px] font-semibold uppercase text-ink-soft">
            {shipment.status.replace(/_/g, " ")}
          </span>
        </div>

        {podError && (
          <div role="alert" className="text-xs text-ctrl-red bg-ctrl-red/10 p-2.5 rounded">
            {podError}
          </div>
        )}
        {podSuccess && (
          <div role="status" className="text-xs text-sage bg-sage/10 p-2.5 rounded font-semibold">
            {podSuccess}
          </div>
        )}

        <form onSubmit={handleCompleteDelivery} className="space-y-3">
          <div>
            <label htmlFor="delivery-otp" className="block text-[11px] uppercase tracking-wider text-ink-soft mb-1">
              Customer Delivery OTP (6-digit)
            </label>
            <input
              id="delivery-otp"
              type="text"
              inputMode="numeric"
              value={deliveryOtp}
              onChange={(e) => setDeliveryOtp(e.target.value)}
              placeholder="e.g. 482910"
              className="w-full border border-border bg-canvas px-3 py-2 text-xs text-ink focus:border-ink focus:outline-hidden"
            />
          </div>
          <div>
            <label htmlFor="proof-photo-url" className="block text-[11px] uppercase tracking-wider text-ink-soft mb-1">
              Or Proof Photo URL
            </label>
            <input
              id="proof-photo-url"
              type="url"
              value={proofPhotoUrl}
              onChange={(e) => setProofPhotoUrl(e.target.value)}
              placeholder="https://..."
              className="w-full border border-border bg-canvas px-3 py-2 text-xs text-ink focus:border-ink focus:outline-hidden"
            />
          </div>
          <button
            type="submit"
            disabled={isSubmittingPod}
            className="type-label w-full bg-sage px-4 py-3 text-xs uppercase tracking-widest text-paper hover:opacity-90 transition-opacity font-bold cursor-pointer disabled:opacity-50"
          >
            Complete Delivery (OTP / Photo URL)
          </button>
        </form>

        <div className="pt-3 border-t border-border space-y-2">
          <label htmlFor="failure-reason" className="block text-[11px] uppercase tracking-wider text-ink-soft">
            Failed Attempt Reason
          </label>
          <input
            id="failure-reason"
            type="text"
            value={failureReason}
            onChange={(e) => setFailureReason(e.target.value)}
            placeholder="Customer unavailable / phone unreachable"
            className="w-full border border-border bg-canvas px-3 py-2 text-xs text-ink focus:border-ink focus:outline-hidden"
          />
          <button
            type="button"
            disabled={isSubmittingPod}
            onClick={handleFailedAttempt}
            className="type-label w-full border border-ctrl-red bg-paper px-4 py-2.5 text-xs uppercase tracking-widest text-ctrl-red hover:bg-ctrl-red/10 transition-colors font-semibold cursor-pointer disabled:opacity-50"
          >
            Report Failed Attempt
          </button>
        </div>
      </div>

      {/* Link to Public Customer View */}
      <div className="mt-4 text-center">
        <Link
          href={`/tracking/${encodeURIComponent(shipment.trackingNumber)}`}
          className="text-xs text-ink-soft underline hover:text-ink"
        >
          Inspect Customer Public Tracking Map &rarr;
        </Link>
      </div>
    </div>
  );
}
