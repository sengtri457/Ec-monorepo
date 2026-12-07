import { ImageResponse } from "next/og";

export const alt = "Clothes™ - Accessible Conscious Luxury";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "72px",
          backgroundColor: "#F6F3EE",
          color: "#141414",
          border: "12px solid #141414",
          fontFamily: "sans-serif",
        }}
      >
        <div
          style={{
            display: "flex",
            fontSize: 22,
            letterSpacing: "0.24em",
            textTransform: "uppercase",
          }}
        >
          Phnom Penh · Cambodia Express Delivery
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
          <div style={{ display: "flex", fontSize: 84, fontWeight: 800, lineHeight: 1.05 }}>
            Clothes™
          </div>
          <div style={{ display: "flex", fontSize: 34, color: "#4A4A4A" }}>
            Accessible Conscious Luxury - Minimalist Everyday Essentials
          </div>
        </div>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            fontSize: 22,
            borderTop: "2px solid #141414",
            paddingTop: "24px",
          }}
        >
          <span>100% Organic Cotton &amp; Natural Linen</span>
          <span>Bakong KHQR · Cash on Delivery</span>
        </div>
      </div>
    ),
    { ...size }
  );
}
