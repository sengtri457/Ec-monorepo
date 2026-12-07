import path from "path";
import type { NextConfig } from "next";

const NO_INDEX_PATHS = [
  "/cart/:path*",
  "/checkout/:path*",
  "/login/:path*",
  "/profile/:path*",
  "/wishlist/:path*",
  "/invoice/:path*",
  "/tracking/:path*",
  "/rider/:path*",
  "/auth/:path*",
];

const nextConfig: NextConfig = {
  output: "standalone",
  outputFileTracingRoot: path.join(__dirname, "../.."),
  transpilePackages: ["@ec/map-basemap"],
  images: {
    formats: ["image/avif", "image/webp"],
    deviceSizes: [640, 828, 1080, 1280, 1920],
    imageSizes: [32, 48, 96, 180, 280, 384],
    remotePatterns: [
      { protocol: "https", hostname: "**" },
      { protocol: "http", hostname: "localhost" },
    ],
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
      ...NO_INDEX_PATHS.map((source) => ({
        source,
        headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }],
      })),
    ];
  },
  env: {
    NEXT_PUBLIC_BAKONG_ACCOUNT_ID:
      process.env.NEXT_PUBLIC_BAKONG_ACCOUNT_ID ||
      process.env.BAKONG_ACCOUNT_ID ||
      "",
    NEXT_PUBLIC_BAKONG_MERCHANT_NAME:
      process.env.NEXT_PUBLIC_BAKONG_MERCHANT_NAME ||
      process.env.BAKONG_MERCHANT_NAME ||
      "",
  },
  experimental: {
    cpus: 1,
  },
};

export default nextConfig;
