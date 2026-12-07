import React, { Suspense } from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup, act } from "@testing-library/react";

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    [key: string]: unknown;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

const mockFetchDeliveryTracking = vi.fn();
const mockUpdateRiderLocation = vi.fn();
const mockUpdateRiderStatus = vi.fn();

vi.mock("@/lib/api", () => ({
  fetchDeliveryTracking: (...args: unknown[]) => mockFetchDeliveryTracking(...args),
  updateRiderLocation: (...args: unknown[]) => mockUpdateRiderLocation(...args),
  updateRiderStatus: (...args: unknown[]) => mockUpdateRiderStatus(...args),
}));

import RiderTrackingPage from "@/app/rider/[trackingNumber]/page";

describe("RiderTrackingPage (Task 99)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.history.replaceState({}, "", "/rider/TRK-999?token=rider-secret-123");
  });

  afterEach(() => {
    cleanup();
  });

  it("passes query ?token= to fetchDeliveryTracking, does not crash when recipientPhone is undefined, and submits POD OTP", async () => {
    mockFetchDeliveryTracking.mockResolvedValue({
      id: "ship-1",
      orderNumber: "ORD-2026-999",
      trackingNumber: "TRK-999",
      courierName: "Clothes Express",
      courierPhone: "+855 12 889 900",
      status: "OUT_FOR_DELIVERY",
      shippingMethodCode: "phnom_penh_express",
      destinationCity: "Phnom Penh",
      destinationAddress: "St 315, Toul Kork",
      recipientName: "Sokha",
      recipientPhone: undefined,
      originLat: 11.5761,
      originLng: 104.8988,
      destLat: 11.5564,
      destLng: 104.9282,
      timeline: [],
      createdAt: "2026-12-07T10:00:00Z",
      updatedAt: "2026-12-07T10:00:00Z",
    });

    mockUpdateRiderStatus.mockResolvedValue({
      ok: true,
      shipment: {
        id: "ship-1",
        orderNumber: "ORD-2026-999",
        trackingNumber: "TRK-999",
        courierName: "Clothes Express",
        courierPhone: "+855 12 889 900",
        status: "DELIVERED",
        shippingMethodCode: "phnom_penh_express",
        destinationCity: "Phnom Penh",
        destinationAddress: "St 315, Toul Kork",
        recipientName: "Sokha",
        recipientPhone: "",
        originLat: 11.5761,
        originLng: 104.8988,
        destLat: 11.5564,
        destLng: 104.9282,
        timeline: [],
        createdAt: "2026-12-07T10:00:00Z",
        updatedAt: "2026-12-07T10:05:00Z",
      },
    });

    await act(async () => {
      render(
        <Suspense fallback={<div>Loading...</div>}>
          <RiderTrackingPage params={Promise.resolve({ trackingNumber: "TRK-999" })} />
        </Suspense>
      );
    });

    await waitFor(() => {
      expect(screen.getByText("Sokha")).toBeTruthy();
    });

    expect(mockFetchDeliveryTracking).toHaveBeenCalledWith("TRK-999", "rider-secret-123");
    expect(screen.queryByText(/Call Recipient/i)).toBeNull();

    const otpInput = screen.getByLabelText(/Delivery OTP/i);
    fireEvent.change(otpInput, { target: { value: "654321" } });

    const completeBtn = screen.getByRole("button", { name: /Complete Delivery/i });
    fireEvent.click(completeBtn);

    await waitFor(() => {
      expect(mockUpdateRiderStatus).toHaveBeenCalledWith(
        "TRK-999",
        expect.objectContaining({ status: "DELIVERED", delivery_otp: "654321" }),
        "rider-secret-123"
      );
    });
  });
});
