# SEO, Open Graph, New-Order Notifications & Bakong KHQR Payment Design (`ec-monorepo`)

**Date:** 2026-12-05  
**Base Branch:** `development` (`23ec415`)  
**Branch:** `docs/seo-og-notifications-khqr-plan`  
**Status:** Approved Design — Ready for TDD Implementation  
**Selected Approach:** Option A — Service-Boundary Idempotent Dispatch + Bakong OpenAPI Adapter + Native Next.js Metadata API

---

## 1. Codebase Inspection & Current State Audit

A full inspection of `apps/web`, `apps/admin`, `backend/api-gateway`, and the Django microservices (`order-service`, `payment-service`, `notification-service`) establishes the baseline for the four requested capabilities:

| Capability | Current Status | Observed Codebase Evidence | Production Gaps |
| :--- | :---: | :--- | :--- |
| **1. SEO** | **Partial (~15%)** | Static `title`/`description` only in `apps/web/app/layout.tsx`, `apps/web/app/catalog/page.tsx`, and `apps/web/app/wishlist/page.tsx`; favicon & apple-icon assets present. | Missing `metadataBase`, `title.template`, and canonical URLs; `apps/web/app/products/[id]/page.tsx` has no `generateMetadata()`; no `robots.ts`, dynamic `sitemap.ts`, or JSON-LD structured data (`Organization`, `WebSite`, `Product`, `BreadcrumbList`); private routes (`/cart`, `/checkout`, `/login`, `/profile`, `/invoice`, `/rider`, and `apps/admin`) lack `noindex`. |
| **2. OG Tags** | **Not Done (0%)** | Zero `openGraph` or `twitter` metadata blocks anywhere in `apps/web`. | No default site Open Graph / Twitter Card tags, no 1200×630 brand fallback OG image, and no dynamic per-product OG title, description, image, or pricing tags for Telegram/Facebook/X previews. |
| **3. Notification (New Order)** | **Partial (~40%)** | `notification-service` already implements Telegram Bot API & SMTP Email dispatchers, DB audit logging (`Notification`), and caller-scoped `GET /api/v1/notifications/`. `order-service` calls `NotificationServiceClient.send_order_confirmation()` only on transition to `PAID`. | `CheckoutView` sends **no notification when a new order is placed** (COD orders never notify anyone); no admin/merchant Telegram alert exists; the Notification Bell in `apps/admin/components/AdminHeader.tsx` is a static button with no click handler, dropdown, or API binding; `Notification` lacks `idempotency_key`, `event_type`, `order_number`, and `is_read` state. |
| **4. Payment (KHQR)** | **Partial (~65%)** | EMVCo dynamic KHQR payload builder + CRC-16/CCITT-FALSE + MD5 hash in `payment-service/apps/payments/khqr.py` and `apps/web/lib/khqr.ts`; server-authoritative order amount check, fail-closed `ALLOW_DEMO_PAYMENT_VERIFICATION`, atomic `select_for_update` payment-to-order sync; `KhqrModal.tsx` standee UI and status polling. | `BAKONG_API_URL` / `BAKONG_API_TOKEN` in `payment-service/config/settings.py` are **unused** — `GET /api/v1/payments/<id>/status/` only reads local DB and never calls Bakong `check_transaction_by_md5`; QR expiry/refresh only resets the client countdown without rotating backend KHQR/MD5; "Simulate Bakong Pay (Test Mode)" is always rendered; `apps/web/app/checkout/page.tsx` silently falls back to a fake offline KHQR modal when checkout fails. |

---

## 2. Architectural Approaches Evaluated

### Option A — Service-Boundary Idempotent Dispatch + Bakong Provider Adapter + Native Next.js Metadata API *(Selected)*
- Keeps the existing 5-service Django architecture and Nginx API Gateway (`/api/v1/notifications/` is already proxied to `notification-service`).
- Uses native Next.js 16 App Router Metadata API (`metadataBase`, `generateMetadata`, `robots.ts`, `sitemap.ts`, `opengraph-image.tsx`) plus JSON-LD scripts.
- Extends `notification-service` with idempotency keys, event types, and read/unread flags so `order-service` dispatches admin Telegram + persisted admin feed notifications on new orders (non-blocking), and `apps/admin` polls `/api/v1/notifications/`.
- Encapsulates Bakong NBC OpenAPI MD5 verification inside `payment-service/apps/payments/providers.py`, invoked automatically during status polling (with short cooldown) and manual verification, with backend QR expiration + rotation and env-gated test mode.
- **Why selected:** Zero new infrastructure (no Redis, Celery, or ASGI/SSE reconfiguration), strict microservice boundary hygiene, auditable cross-device admin read state, and clean upgrade path to the broader `2026-12-03` outbox worker if volume scales.

### Option B — Transactional Outbox Worker + SSE Real-Time Admin Stream *(Deferred)*
- Adds `OrderOutboxEvent` + background CronJob worker in `order-service` and an SSE stream in `notification-service`/Nginx.
- **Trade-off:** Automatic retry durability and sub-second bell updates, but adds worker deployment and Nginx/WSGI streaming complexity beyond this focused scope.

### Option C — Direct Order Polling Without `notification-service` *(Rejected)*
- Admin Bell polls `order-service` orders directly with `localStorage` seen markers; `order-service` calls Telegram Bot API directly.
- **Trade-off:** Bypasses `notification-service` audit records, loses shared admin read/unread state across browsers, and lacks server-side deduplication.

---

## 3. End-to-End Architecture Overview

```mermaid
flowchart LR
    Crawler["Search Engines & Social Crawlers<br/>(Google, Telegram, Facebook, X)"] -->|"SSR Metadata, OG Image, JSON-LD,<br/>robots.txt, sitemap.xml"| WebApp["apps/web (Next.js 16)"]
    Customer["Customer Browser"] -->|"Checkout & KHQR Polling"| Gateway["Nginx API Gateway (:80 / :8000)"]
    AdminUI["apps/admin<br/>AdminHeader Notification Bell"] -->|"Poll unread + Mark Read"| Gateway

    Gateway -->|"/api/v1/orders/"| OrderSvc["order-service (:8003)"]
    Gateway -->|"/api/v1/payments/"| PaySvc["payment-service (:8004)"]
    Gateway -->|"/api/v1/notifications/"| NotifSvc["notification-service (:8005)"]

    OrderSvc -->|"Idempotent Admin Alert<br/>(ORDER_PLACED_COD / ORDER_PLACED_KHQR / ORDER_PAID)"| NotifSvc
    PaySvc -->|"POST /check_transaction_by_md5<br/>(Bearer BAKONG_API_TOKEN)"| Bakong["NBC Bakong OpenAPI"]
    PaySvc -->|"PATCH /internal/orders/<id>/status/ (PAID)"| OrderSvc
    NotifSvc -->|"sendMessage"| Telegram["Admin Telegram Bot / Group"]
    NotifSvc -->|"Persisted Admin Feed"| NotifDB[("notification_db")]
```

---

## 4. Detailed Component Design

### 4.1 Pillar 1 & 2 — SEO & Open Graph (`apps/web`, `apps/admin`)

#### A. Centralized SEO Configuration (`apps/web/lib/seo.ts`)
- Resolve canonical site origin from `NEXT_PUBLIC_SITE_URL` (fallback `http://localhost:3000`, trailing slash stripped).
- Export helper builders:
  - `getSiteUrl(): string` and `absoluteUrl(pathOrUrl: string): string` (handles relative `/collection/...` paths and already-absolute `https://...` URLs).
  - `buildOrganizationJsonLd()`, `buildWebSiteJsonLd()`, `buildProductJsonLd(product)`, and `buildBreadcrumbJsonLd(items)`.
  - `NO_INDEX_METADATA: Metadata` (`robots: { index: false, follow: false }`).
  - Safe JSON-LD serializer escaping `<` as `\u003c` to prevent inline script injection.

#### B. Root Metadata & Generated OG Image (`apps/web/app/layout.tsx`, `apps/web/app/opengraph-image.tsx`)
- Root `metadata` defines:
  - `metadataBase: new URL(getSiteUrl())`
  - `title: { default: "Clothes™ — Accessible Conscious Luxury", template: "%s | Clothes™" }`
  - `description`, `keywords`, `alternates: { canonical: "/" }`
  - `openGraph`: `type: "website"`, `locale: "en_US"`, `siteName: "Clothes™"`, `url: "/"`, default `title`, `description`, `images: [{ url: "/opengraph-image", width: 1200, height: 630, alt: "Clothes™ — Accessible Conscious Luxury" }]`
  - `twitter`: `card: "summary_large_image"`, `title`, `description`, `images: ["/opengraph-image"]`
- Add `apps/web/app/opengraph-image.tsx` using Next.js `ImageResponse` (`1200×630`, `contentType = "image/png"`) rendering a clean editorial Clothes™ brand card (no external font fetches that fail offline/in CI).
- Render `<JsonLd data={buildOrganizationJsonLd()} />` and `<JsonLd data={buildWebSiteJsonLd()} />` on `apps/web/app/page.tsx`.

#### C. Dynamic Product & Catalog Metadata (`apps/web/app/products/[id]/page.tsx`, `apps/web/app/catalog/page.tsx`)
- **`/products/[id]`:** Add `generateMetadata({ params })`:
  - Deduplicate server fetch with React `cache(fetchProductDetail)` so metadata + page body hit `product-service` once per request.
  - Return `title: product.title`, trimmed `description` (fallback synthesized from title, category, fabric, and USD price), `alternates: { canonical: `/products/${product.slug || product.id}` }`.
  - Populate `openGraph` (`type: "website"`, `title`, `description`, `url`, `images: [{ url: absoluteUrl(product.thumbnail), alt: product.title }]`) and `twitter` (`card: "summary_large_image"`), plus `other` meta tags `product:price:amount` and `product:price:currency` (`USD`).
  - When product is missing, return `title: "Product Not Found"` with `robots: { index: false, follow: false }`.
  - Render `Product` JSON-LD (SKU/id, `offers` with `price`, `priceCurrency: "USD"`, `availability: InStock | OutOfStock`, `url`) and `BreadcrumbList` JSON-LD on the page.
- **`/catalog`:** Upgrade metadata with canonical `/catalog`, `openGraph`, and `twitter` tags; support searchParam-aware title/description when `audience` or `dept` is passed.

#### D. Crawlability & Indexing Guards (`apps/web/app/robots.ts`, `apps/web/app/sitemap.ts`, Private Routes, `apps/admin`)
- **`apps/web/app/robots.ts`:** Allow `/`, `/catalog`, `/products/`; disallow `/cart`, `/checkout`, `/login`, `/profile`, `/invoice`, `/rider`, `/tracking`, `/auth`, `/api`; declare `sitemap: `${getSiteUrl()}/sitemap.xml``.
- **`apps/web/app/sitemap.ts`:** Dynamically fetch active products via `fetchCatalogProducts()` and emit entries for `/`, `/catalog`, and `/products/${p.slug || p.id}` (gracefully degrades to static core routes if backend is unreachable during build/startup).
- **Route-level `noindex`:** Add server `layout.tsx` exports (`NO_INDEX_METADATA`) for `"use client"` private routes (`/cart`, `/checkout`, `/login`, `/profile`, `/rider`, `/auth`, `/tracking`), add `NO_INDEX_METADATA` directly on Server Components `apps/web/app/invoice/[orderId]/page.tsx` and `apps/web/app/tracking/[trackingNumber]/page.tsx`, and add `robots: { index: false, follow: false }` to `apps/admin/app/layout.tsx`.

---

### 4.2 Pillar 3 — New Order Notifications (`notification-service`, `order-service`, `apps/admin`)

#### A. `notification-service` Schema, Idempotency & Read State
- Extend `Notification` (`backend/services/notification-service/apps/notifications/models.py`):
  - `CHANNEL_CHOICES`: add `('ADMIN_IN_APP', 'Admin Dashboard')` alongside `'EMAIL'` and `'TELEGRAM'`.
  - `event_type = models.CharField(max_length=40, blank=True, db_index=True)` (e.g., `NEW_ORDER_COD`, `NEW_ORDER_KHQR`, `ORDER_PAID`).
  - `order_number = models.CharField(max_length=50, blank=True, db_index=True)` (enables direct `/orders/<order_number>` links in Admin UI).
  - `idempotency_key = models.CharField(max_length=128, unique=True, null=True, blank=True)` (prevents duplicate alerts on retries/webhooks).
  - `is_read = models.BooleanField(default=False, db_index=True)` and `read_at = models.DateTimeField(null=True, blank=True)`.
  - `metadata = models.JSONField(default=dict, blank=True)` (customer name, total_usd, payment_method, item_count).
- `POST /internal/notifications/`:
  - If `idempotency_key` already exists, return the existing serialized record with `200 OK` without re-dispatching.
  - For `ADMIN_IN_APP`, mark `status = 'SENT'` and `sent_at = timezone.now()` immediately (persisted feed record; no external network call).
  - For `TELEGRAM`, send formatted text to `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` (fallback `recipient`) with `parse_mode` safe plain text (avoids Markdown escaping failures on customer names/notes).
- Staff/Admin feed endpoints (protected by `IsAuthenticatedOrInternalService`, scoped to staff/admin for read mutations):
  - `GET /api/v1/notifications/`: add query filters `channel`, `event_type`, `unread_only=true|false`; include `unread_count` header or dedicated `GET /api/v1/notifications/unread-count/` endpoint returning `{"unread_count": N}` for lightweight polling.
  - `PATCH /api/v1/notifications/<uuid:id>/read/`: sets `is_read=True`, `read_at=now()`, returns updated notification (`200 OK`).
  - `POST /api/v1/notifications/mark-all-read/`: bulk-marks caller-visible unread `ADMIN_IN_APP` notifications as read and returns `{"updated": count}`.

#### B. `order-service` New-Order Dispatch Hooks
- Extend `NotificationServiceClient` (`backend/services/order-service/apps/orders/client.py`):
  - Add `notify_admin_new_order(order, payment_method: str, event_type: str)` which sends two idempotent internal POSTs to `notification-service`:
    1. `channel="ADMIN_IN_APP"`, `recipient="admin-dashboard"`, `idempotency_key=f"admin-inapp:{event_type}:{order.id}"`, populated with `order_number`, `subject`, concise summary `message`, and `metadata` (`customer_name`, `customer_phone`, `total_usd`, `payment_method`, `item_count`, `city_province`).
    2. `channel="TELEGRAM"`, `recipient="admin-telegram"`, `idempotency_key=f"admin-tg:{event_type}:{order.id}"`, formatted with order number, payment method/status, customer name/phone, shipping city, item summary, and total USD/KHR.
  - Failures are caught and logged at `WARNING` level — never aborting checkout or payment confirmation.
- Trigger points in `backend/services/order-service/apps/orders/views.py`:
  - **`CheckoutView.post()`**:
    - If `pay_method == 'COD'`: after stock confirmation and shipment creation, invoke `notify_admin_new_order(order, payment_method='COD', event_type='NEW_ORDER_COD')`.
    - If `pay_method != 'COD'` (e.g., `KHQR`): invoke `notify_admin_new_order(order, payment_method=pay_method, event_type='NEW_ORDER_PLACED')`.
  - **`InternalOrderStatusUpdateView.patch()` & `AdminOrderDetailView.patch()`**:
    - On transition to `payment_status == 'PAID'`, keep existing customer `send_order_confirmation(order)` AND invoke `notify_admin_new_order(order, payment_method='KHQR', event_type='ORDER_PAID')` (distinct `idempotency_key` so admin gets notified when a pending KHQR order settles).

#### C. `apps/admin` Live Notification Bell (`AdminHeader.tsx` + `NotificationBell.tsx`)
- Add `apps/admin/lib/api/notificationsApi.ts` wrapping `adminApiClient`:
  - `fetchAdminNotifications({ channel: "ADMIN_IN_APP", unreadOnly?, pageSize? })`
  - `fetchUnreadNotificationCount()`
  - `markNotificationRead(id)`
  - `markAllNotificationsRead()`
- Create `apps/admin/components/NotificationBell.tsx` and mount it in `apps/admin/components/AdminHeader.tsx` replacing the static bell button:
  - Polls unread notifications every 20 seconds while tab is visible (`document.visibilityState === "visible"`), pausing on background tabs and cleaning up on unmount.
  - Displays live numeric badge (`9+` cap) when `unreadCount > 0` (no fake red dot when 0).
  - Opens an accessible dropdown (`role="menu"`, Escape/outside-click close) showing recent order alerts with event badge (`COD`, `KHQR Paid`, `New Order`), customer name, USD total, relative timestamp, unread dot, and deep-link to `/orders/${n.order_number}` (marks read on click).
  - Includes "Mark all read" action and graceful empty/error states.

---

### 4.3 Pillar 4 — Bakong KHQR Payment (`payment-service`, `apps/web`)

#### A. `payment-service` Bakong OpenAPI Provider & Expiry Model
- Schema update (`backend/services/payment-service/apps/payments/models.py`):
  - Add `expires_at = models.DateTimeField(null=True, blank=True, db_index=True)`.
  - Add `last_checked_at = models.DateTimeField(null=True, blank=True)` (enforces server-side polling cooldown to Bakong OpenAPI).
  - Add `provider_reference = models.CharField(max_length=150, blank=True)` (stores Bakong transaction hash returned by `check_transaction_by_md5`).
  - Add `('EXPIRED', 'Expired')` to `PAYMENT_STATUS_CHOICES` (or mark expired lazily when `status == 'PENDING' and expires_at and now >= expires_at`).
- Update `generate_khqr_payload()` in `backend/services/payment-service/apps/payments/khqr.py`:
  - Support `expiration_minutes: int | None = None` (default 15 minutes for checkout payments, matching `product-service` stock reservation TTL; preserves backward compatibility with `expiration_days`).
- Create `backend/services/payment-service/apps/payments/providers.py` with `BakongOpenAPIProvider`:
  - Reads `BAKONG_API_URL` (default `https://api-bakong.nbc.gov.kh/v1/`) and `BAKONG_API_TOKEN` from `os.environ` / `django.conf.settings`.
  - `is_configured() -> bool`: True iff `BAKONG_API_TOKEN` is non-empty.
  - `check_transaction_by_md5(md5_hash: str, timeout: int = 8) -> BakongCheckResult`:
    - Sends `POST {base_url}/check_transaction_by_md5` with `{"md5": md5_hash}` and `Authorization: Bearer {token}`.
    - Interprets NBC Bakong OpenAPI response contract: `responseCode == 0` and non-empty `data` => `paid=True`, extracting `provider_reference = data.get("hash") or data.get("externalRef") or md5_hash` and validating `data.get("amount")` / `currency` match when returned.
    - Non-zero `responseCode` (e.g. `1` = transaction not found yet) => `paid=False`.
    - Network/HTTP 5xx errors raise `BakongProviderError` (logged, returns current `PENDING` state cleanly on polling rather than crashing the modal).
- Endpoint updates in `backend/services/payment-service/apps/payments/views.py` & `urls.py`:
  - **`POST /api/v1/payments/`**: sets `expires_at = timezone.now() + timedelta(minutes=KHQR_TTL_MINUTES)` (default `15`) and generates KHQR with `expiration_minutes=KHQR_TTL_MINUTES`. If an existing `PENDING` payment is already expired, rotate its KHQR payload/MD5 and extend `expires_at` before returning it.
  - **`GET /api/v1/payments/<uuid:id>/status/`**: dedicated `PaymentStatusView` (authorizes order ownership identically to `PaymentDetailView`):
    - If `payment.status == 'PENDING'` and `payment.payment_method == 'KHQR'`:
      - If `payment.expires_at` has passed, transition `status = 'EXPIRED'` and return it.
      - Else if `BakongOpenAPIProvider.is_configured()` and (`last_checked_at` is null or `>= 3s` old), stamp `last_checked_at` and call `check_transaction_by_md5(payment.khqr_md5)`. On `paid=True`, atomically invoke `_complete_payment_and_notify(payment.id, 'BAKONG_OPENAPI_VERIFIED', raw_data, provider_reference=...)`.
    - Return serialized payment including `expires_at`, `is_expired`, and `provider_reference`.
  - **`POST /api/v1/payments/<uuid:id>/refresh/`**: authorizes order ownership; rejects `COMPLETED`/`REFUNDED` (`400`); validates order is not `CANCELLED`/`PAID` with `order-service`; generates a fresh dynamic KHQR payload + MD5 + new `expires_at` (`+15m`), resets `status = 'PENDING'`, logs `PaymentTransaction(action='KHQR_REFRESHED')`, and returns `200 OK` with updated payment payload.
  - **`POST /api/v1/payments/<uuid:id>/verify/`**:
    - If `BakongOpenAPIProvider.is_configured()` and caller is not internal: performs a live `check_transaction_by_md5` first (returning `402`/`202` `PAYMENT_NOT_YET_RECEIVED` if unpaid) instead of blindly simulating.
    - Only falls back to demo simulation when `not BakongOpenAPIProvider.is_configured()` AND `_demo_verification_enabled()` is True; otherwise fails closed with `403 FORBIDDEN`.

#### B. `apps/web` Checkout & KHQR Modal Hardening
- **`apps/web/lib/api.ts`:**
  - Include `expires_at?: string` and `status: "PENDING" | "COMPLETED" | "FAILED" | "EXPIRED"` on `CheckoutApiResponse["payment"]` and `checkPaymentStatus()`.
  - Add `refreshKhqrPayment(paymentId: string, orderToken?: string)` calling `POST /payments/${paymentId}/refresh/`.
  - Fail closed in `submitOrderCheckout()` when `paymentMethod === "khqr"` and payment-service creation fails (throw a clear actionable error instead of returning `payment: undefined` and fabricating a client-side fake QR).
- **`apps/web/components/KhqrModal.tsx`:**
  - Compute countdown from server `expiresAt` (falling back to 300s only if omitted); update state when backend reports `status === "EXPIRED"`.
  - Wire **"Refresh Payment QR"** button to call `refreshKhqrPayment(paymentId, orderToken)` and update the rendered `activePayload` and `expiresAt` from the backend response (with loading/error state).
  - Gate **"Simulate Bakong Pay (Test Mode)"** strictly behind `process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT === "true"` — completely hidden in production builds.
- **`apps/web/app/checkout/page.tsx`:**
  - Remove the silent offline fake-order `catch` block (`apps/web/app/checkout/page.tsx:277-303`). Display a clear `role="alert"` inline error banner (`serverError`) so the customer can retry without losing their cart or getting a fake unpaid order.

---

## 5. Environment Variables & Security Guardrails

| Service / App | Variable | Default | Notes |
| :--- | :--- | :--- | :--- |
| `apps/web` | `NEXT_PUBLIC_SITE_URL` | `http://localhost:3000` | Canonical domain for `metadataBase`, OG URLs, `robots.txt`, `sitemap.xml` |
| `apps/web` | `NEXT_PUBLIC_ALLOW_DEMO_PAYMENT` | `false` | Must remain `false` in production; hides KHQR simulator button |
| `payment-service` | `BAKONG_API_URL` | `https://api-bakong.nbc.gov.kh/v1/` | NBC Bakong OpenAPI base URL |
| `payment-service` | `BAKONG_API_TOKEN` | `""` | Secret Bearer token; never committed, injected via runtime secret |
| `payment-service` | `KHQR_EXPIRATION_MINUTES` | `15` | Synced with `product-service` stock reservation TTL |
| `payment-service` | `BAKONG_POLL_COOLDOWN_SECONDS` | `3` | Server-side throttle protecting Bakong OpenAPI from aggressive client polling |
| `notification-service` | `TELEGRAM_BOT_TOKEN` | `""` | Store admin Telegram Bot token (runtime secret) |
| `notification-service` | `TELEGRAM_CHAT_ID` | `""` | Target admin chat/group ID |

- **Zero secret leaks:** All `.env.example` updates use blank values or non-secret placeholders; Gitleaks must pass cleanly.
- **Anti-slop comment hygiene:** New code strictly follows `.agents/skills/antislop-code/SKILL.md` — no decorative banners, no line-by-line narration, no obvious comments, only concise single-line comments explaining non-obvious constraints or protocol rules.
- **Fail-closed payments:** Never mark KHQR paid on client-side assertions or offline fallbacks.

---

## 6. Verification & Sign-Off Strategy

Every task in the implementation plan follows **TDD (Red → Green → Refactor)**:
1. **Backend:** `pytest` across `notification-service`, `order-service`, `payment-service`, plus `makemigrations --check --dry-run` and `ruff check`.
2. **Frontend:** `vitest run` across `apps/web` (SEO helpers, JSON-LD, `KhqrModal` refresh/gating, checkout error handling) and `apps/admin` (`NotificationBell` polling/mark-read + API client), plus `pnpm typecheck`, `pnpm lint`, and `pnpm build`.
3. **Security & Live Smoke Checks:** Gitleaks scan, curl checks on `/robots.txt`, `/sitemap.xml`, `/opengraph-image`, product page `<meta property="og:*">` & `<script type="application/ld+json">`, and end-to-end COD + KHQR order alert checks.
