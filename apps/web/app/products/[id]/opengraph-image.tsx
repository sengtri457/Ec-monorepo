import fs from "node:fs/promises";
import path from "node:path";
import { ImageResponse } from "next/og";
import { fetchProductDetail } from "@/lib/api";
import { SITE_NAME } from "@/lib/seo";

export const runtime = "nodejs";
export const alt = "Clothes™ Product Preview";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

async function resolvePublicFilePath(relativePath: string): Promise<string | null> {
  const cleanRel = relativePath.replace(/^\/+/, "");
  const candidates = [
    path.join(process.cwd(), "public", cleanRel),
    path.join(process.cwd(), "apps", "web", "public", cleanRel),
  ];
  for (const candidate of candidates) {
    try {
      await fs.access(candidate);
      return candidate;
    } catch {
      // Check next candidate root for monorepo vs app-scoped execution.
    }
  }
  return null;
}

async function resolveProductPngDataUri(thumbnail?: string): Promise<string | null> {
  if (!thumbnail) return null;

  try {
    let rawBuffer: Buffer | null = null;

    if (/^https?:\/\//i.test(thumbnail)) {
      const res = await fetch(thumbnail, { signal: AbortSignal.timeout(3000) });
      if (!res.ok) return null;
      rawBuffer = Buffer.from(await res.arrayBuffer());
    } else if (thumbnail.startsWith("/")) {
      const pngCandidate = thumbnail.replace(/\.webp$/i, ".png");
      const pngPath = await resolvePublicFilePath(pngCandidate);
      if (pngPath) {
        rawBuffer = await fs.readFile(pngPath);
      } else {
        const localPath = await resolvePublicFilePath(thumbnail);
        if (localPath) {
          rawBuffer = await fs.readFile(localPath);
        }
      }
    }

    if (!rawBuffer) return null;

    const sharp = (await import("sharp")).default;
    const pngBuffer = await sharp(rawBuffer)
      .resize(400, 440, {
        fit: "contain",
        background: { r: 255, g: 255, b: 255, alpha: 0 },
      })
      .png()
      .toBuffer();

    return `data:image/png;base64,${pngBuffer.toString("base64")}`;
  } catch {
    return null;
  }
}

export default async function ProductOpenGraphImage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const product = await fetchProductDetail(id);

  if (!product) {
    return new ImageResponse(
      (
        <div
          style={{
            width: "100%",
            height: "100%",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            padding: "64px",
            backgroundColor: "#FAFAF8",
            color: "#1A1A1A",
            border: "10px solid #1A1A1A",
            fontFamily: "sans-serif",
          }}
        >
          <div style={{ display: "flex", fontSize: 22, letterSpacing: "0.2em", textTransform: "uppercase" }}>
            {SITE_NAME} Cambodia
          </div>
          <div style={{ display: "flex", fontSize: 64, fontWeight: 800 }}>
            Minimalist Everyday Wear
          </div>
          <div style={{ display: "flex", fontSize: 24, color: "#525866" }}>
            Phnom Penh Express | Bakong KHQR &amp; Cash on Delivery
          </div>
        </div>
      ),
      { ...size }
    );
  }

  const imageDataUri = await resolveProductPngDataUri(product.thumbnail);
  const formattedPrice = Number(product.price).toFixed(2);
  const inStock = (product.stock ?? 0) > 0;

  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "row",
          justifyContent: "space-between",
          padding: "52px",
          backgroundColor: "#FAFAF8",
          color: "#1A1A1A",
          border: "10px solid #1A1A1A",
          fontFamily: "sans-serif",
          gap: "40px",
        }}
      >
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            flex: 1,
          }}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "12px",
                fontSize: 20,
                letterSpacing: "0.2em",
                textTransform: "uppercase",
                color: "#A35C49",
                fontWeight: 700,
              }}
            >
              <span>{SITE_NAME}</span>
              <span>|</span>
              <span>{product.category || "Apparel"}</span>
            </div>

            <div
              style={{
                display: "flex",
                fontSize: 54,
                fontWeight: 800,
                lineHeight: 1.08,
                color: "#1A1A1A",
              }}
            >
              {product.title}
            </div>

            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "18px",
                marginTop: "6px",
              }}
            >
              <div
                style={{
                  display: "flex",
                  fontSize: 40,
                  fontWeight: 800,
                  color: "#1A1A1A",
                }}
              >
                ${formattedPrice} USD
              </div>
              <div
                style={{
                  display: "flex",
                  padding: "6px 14px",
                  fontSize: 18,
                  fontWeight: 700,
                  textTransform: "uppercase",
                  border: "2px solid #1A1A1A",
                  backgroundColor: inStock ? "#FFFFFF" : "#F4F4F0",
                  color: inStock ? "#2B5B3C" : "#525866",
                }}
              >
                {inStock ? "In Stock" : "Out of Stock"}
              </div>
            </div>

            {product.fabric && (
              <div style={{ display: "flex", fontSize: 22, color: "#525866" }}>
                Fabric: {product.fabric}
              </div>
            )}
          </div>

          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              borderTop: "2px solid #1A1A1A",
              paddingTop: "18px",
              fontSize: 19,
              color: "#525866",
            }}
          >
            <span>Phnom Penh Express (1-3h)</span>
            <span>Bakong KHQR | COD</span>
          </div>
        </div>

        <div
          style={{
            width: "430px",
            height: "100%",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            backgroundColor: "#FFFFFF",
            border: "2px solid #D9D9D9",
            padding: "20px",
          }}
        >
          {imageDataUri ? (
            // Satori ImageResponse renders static HTML elements and cannot use next/image.
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={imageDataUri}
              alt={product.title}
              width={390}
              height={430}
              style={{ objectFit: "contain" }}
            />
          ) : (
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: "10px",
                textAlign: "center",
                color: "#525866",
                fontSize: 24,
              }}
            >
              <span style={{ fontSize: 38, fontWeight: 800, color: "#1A1A1A" }}>{SITE_NAME}</span>
              <span>{product.category || "Apparel"}</span>
            </div>
          )}
        </div>
      </div>
    ),
    { ...size }
  );
}
