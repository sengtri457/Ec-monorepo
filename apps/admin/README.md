# 🛠️ Clothes™ — Operations & Fleet Dispatch Admin Portal

<div align="center">

[![Next.js](https://img.shields.io/badge/Next.js-16.4.6-black?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19.3.0-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![Vitest](https://img.shields.io/badge/Vitest-Tested-FCC72B?style=for-the-badge&logo=vitest&logoColor=black)](https://vitest.dev/)

<p align="center">
  <strong>"Operational Command & Fleet Dispatch"</strong><br />
  A high-performance management dashboard for store managers, fulfillment coordinators, and dispatch operators.
</p>

</div>

---

## 📖 Overview

The **Admin Portal** (`@ec/admin`) provides full visibility and control over the e-commerce lifecycle, including real-time order tracking, state transitions, courier dispatch coordinates, catalog inventory updates, and delivery fulfillment monitoring across Cambodia provinces.

Built on **Next.js 16 App Router** and **React 19**, it utilizes `@ec/map-basemap` to render dark-mode OpenFreeMap vector tiles with MapLibre GL for tracking live fleet delivery routes without external third-party tracking subscriptions.

---

## ✨ Key Features

- 📦 **Order Lifecycle Management**: View, filter, and transition order statuses (`PENDING`, `CONFIRMED`, `PAID`, `SHIPPED`, `DELIVERED`, `CANCELLED`).
- 🛵 **Courier Dispatch & GPS Sharing**: Generates authenticated, copyable courier URLs equipped with unique `rider_token` credentials so dispatchers can share live mobile telemetry views with riders.
- 🗺️ **Fleet Dispatch Map (`FleetDispatchMap`)**: Interactive dark vector map powered by `@ec/map-basemap` and MapLibre GL, displaying store fulfillment hubs, live courier GPS pins, destination addresses, and route polylines.
- 📊 **Product Catalog & Stock Controls**: Inspect inventory levels, manage variant attributes, and view active stock reservations.
- 🔐 **Administrative Guardrails**: Integrated with backend staff/superuser JWT authorization and timing-safe token verification.

---

## 🛠️ Tech Stack

- **Framework:** [Next.js 16](https://nextjs.org/) (App Router, Turbopack)
- **UI Library:** [React 19](https://react.dev/)
- **Styling:** [Tailwind CSS v4](https://tailwindcss.com/) with PostCSS
- **Mapping Engine:** [MapLibre GL](https://maplibre.org/) via shared `@ec/map-basemap` package
- **Icons:** [Lucide React](https://lucide.dev/)
- **Testing:** [Vitest](https://vitest.dev/) with `@testing-library/react` and `jsdom`

---

## 📂 Project Structure

```text
apps/admin/
├── app/                              # Next.js App Router routes & layouts
│   ├── layout.tsx                    # Root layout with sidebar navigation
│   ├── page.tsx                      # Dashboard overview & key metrics
│   ├── globals.css                   # Global styling & dark mode definitions
│   ├── orders/                       # Order listing & management
│   │   ├── page.tsx                  # Order table with status filtering
│   │   └── [orderNumber]/page.tsx    # Order detail, timeline & courier link
│   ├── products/                     # Product catalog management
│   └── fleet/                        # Real-time fleet tracking & dispatch
├── components/                       # UI components
│   ├── FleetDispatchMap.tsx          # MapLibre dark vector fleet map
│   ├── AdminSidebar.tsx              # Portal navigation sidebar
│   └── StatusBadge.tsx               # Order & payment status pills
├── context/                          # Admin context & authentication state
├── lib/                              # API client & data formatters
├── public/                           # Static assets & maplibre worker
└── __tests__/                        # Vitest unit & integration tests
```

---

## 🚀 Getting Started

### 1. Environment Configuration

Copy the example environment file:

```bash
cp .env.example .env.local
```

Configurable variables:

```env
# URL pointing to the Nginx API Gateway or Backend directly
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

### 2. Install & Run Locally

```bash
# From monorepo root:
pnpm --filter @ec/admin dev

# Or from inside apps/admin:
pnpm dev
```

The portal runs by default on [http://localhost:3001](http://localhost:3001).

### 3. Running Tests & Quality Checks

```bash
# Run unit tests with Vitest
pnpm test

# Run TypeScript type check
pnpm typecheck

# Run ESLint
pnpm lint

# Build standalone production bundle
pnpm build
```

---

## 🗺️ MapLibre Worker Syncing

To ensure offline and CSP-compliant vector map rendering without external CDN scripts, MapLibre GL web workers are synchronized to `public/maplibre-gl-worker.mjs` before each build and development session via the `sync:worker` npm script.
