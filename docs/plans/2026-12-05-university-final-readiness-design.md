# University Final FullStack & DevOps Readiness Design (`ec-monorepo`)

**Date:** 2026-12-05  
**Base Branch:** `development` (`32fc3f2`)  
**Planning Branch:** `docs/university-final-readiness-plan`  
**Target Runtimes:** Docker Compose (`--profile all`) AND Kubernetes (Kustomize `overlays/local` + hardened `base`)  
**Selected Approach:** Approach 1 (4-Wave Incremental Hardening inside the 5-Service Boundary, Zero New Broker Infrastructure)  
**Status:** Ready for Implementation Review (Supersedes Pending Tasks 69 to 82 from `2026-12-03`)

---

## 1. Executive Summary & Audit Findings Baseline

An evidence-first FullStack and DevOps audit of `ec-monorepo` at `32fc3f2` confirmed strong architectural fundamentals (70/70 frontend unit tests, 85/85 verified non-auth microservice tests, zero Django migration drift, MapLibre GL tracking, SEO/OG metadata, Admin NotificationBell, and Bakong OpenAPI MD5 polling), while exposing critical demo blockers, cross-stack drift, security gaps, and Antislop Hard Gate violations.

| Layer | Verified Findings Addressed by This Design |
| :--- | :--- |
| **User Flows & Frontend (`apps/web`)** | Infinite redirect loop between `/login` and `/checkout` when clicking "Continue as Guest"; Rider portal runtime crash (`shipment.recipientPhone.replace` on sanitized public tracking payload); undefined Tailwind `forest` token breaking 20+ UI elements (including invisible Rider Call button and KhqrModal success checkmark); duplicate KHQR orders on modal close/retry; `OrderHistoryTab` rendering `SHIPPED`/`CANCELLED` as `Pending`, injecting fake `DEMO_ORDERS` (404 on click), and hardcoding blazer thumbnails; `InvoiceClient` contradicting payment status; fake `setTimeout` password change; broken links (`/catalog?dept=footwear`, `#pieces`, `https://t.me/`, denim menu filter -> `sweater`); fake reviews, hardcoded counts, dead `Fit & Size Guide`, nonexistent `WELCOME10` promo promise; discarded JWT refresh token; port `:8000` default fallback. |
| **Admin Portal (`apps/admin`)** | Orders payment filter sends `PENDING`/`FAILED` instead of `UNPAID`/`PAID`/`REFUNDED` (returns 0 results); `Mark Payment Paid` button shown on `CANCELLED` orders; Dispatch queue fetches `CONFIRMED` only in `catch` and uses hardcoded `INITIAL_COURIERS` with random jitter; Inventory ignores `?search=` deep-links and backend ignores `limit`/`offset`; Overview renders fabricated `$246k+` `SalesTrajectoryChart` ("Live Aggregate") and hardcoded `+5.8%` / `92.4% of goal`; dead `⌘K` header search bar; coral-tinted Gateway status pill hardcoding `"Port 80"`; production admin credentials pre-filled in login state and `"Design Tokens Normalized"` dev footer copy. |
| **Microservices & Sagas (`backend/services/*`)** | KHQR refresh extends payment TTL without extending `product-service` stock reservation (risking `502 ORDER_SYNC_FAILED` after real payment); `AdminOrderStatusUpdateView` never syncs `DeliveryShipment` or timeline; COD orders start `PENDING` (missing from `pending_fulfillment` stats) while shipment starts `PACKED` with fabricated `now - 5m` timestamp; missing `Order.payment_method` (COD payments emit alerts labeled `KHQR`); `BakongOpenAPIProvider` swallows HTTP `401`/`403` silently; `product-service`/`order-service`/`payment-service`/`notification-service` accept JWT refresh tokens as access/admin Bearer tokens; dead `/api/v1/cart/` API unused by `CartContext`; drifted `packages/py-common` (broken pytest collection, conflicting Tag 29/MCC KHQR logic); slow PBKDF2 hashing in `user-service` tests (>120s). |
| **DevOps, K8s, Docker & CI/CD** | `main` branch is **137 commits behind** `development`; K8s `gateway-nginx-configmap.yaml` misses CORS/`OPTIONS` on `/api/v1/health`; K8s ConfigMaps/Deployments/scripts miss PR #30 to #32 env vars & secrets (`BAKONG_API_TOKEN`, `TELEGRAM_*`, `SMTP_*`, `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_ALLOW_DEMO_PAYMENT`); plaintext secrets committed in K8s `base/secrets/services-secrets.yaml`; `web` livenessProbe hits SSR `/` (cascading CrashLoop risk); K8s lacks `NetworkPolicy`, pod `securityContext`, `RollingUpdate`, `HPA`/PDB; Postgres init SQL lacks `REVOKE CONNECT ... FROM PUBLIC`; Docker Compose lacks reservation reaper & outbox worker and uses static Nginx upstreams; no 1-command demo bootstrap seed (`seed_users.py` `.pop()` mutation bug, duplicate product seeds); CI runs SQLite only, skips `py-common`, Kustomize, Compose validation, and Trivy scans; no `X-Request-ID` tracing or DB backup runbook; tracked `apps/web/package-lock.json`, missing `LICENSE`, outdated `README.md` ports/namespaces/Django version. |

---

## 2. Architectural Decisions & Trade-Offs

### 2.1 Selected Approach (Approach 1: 4-Wave Incremental Hardening)
We retain the 5-service Django boundary (`user-service`, `product-service`, `order-service`, `payment-service`, `notification-service`), Nginx API Gateway, and two Next.js 16 frontends (`apps/web`, `apps/admin`), upgrading workflows and cloud-native DevOps posture in **4 independent, ship-ready waves**:
1. **Wave 1 (Tasks 93 to 99):** P0 demo blockers, distributed KHQR/stock saga safety, security hardening, and Antislop Hard Gate remediation.
2. **Wave 2 (Tasks 100 to 105):** Missing core e-commerce workflows (Password Change/Reset, Refunds, Self-Cancel, Returns/RMA, Persistent Couriers + Rider POD, Transactional Outbox, Cart API Sync).
3. **Wave 3 (Tasks 106 to 109):** Docker Compose + Kubernetes parity, zero-trust K8s hardening, dynamic Nginx DNS, and 1-command idempotent demo bootstrap.
4. **Wave 4 (Tasks 110 to 112):** Observability (`X-Request-ID`, structured JSON logs, DB backup/restore), DevSecOps CI gates (PostgreSQL CI, `py-common`, Kustomize, Compose, Trivy), repo hygiene, and `development` -> `main` release verification.

### 2.2 Architecture Decision Record (ADR-001): Logical Multi-DB PostgreSQL + Transactional Outbox
- **Decision:** Keep one PostgreSQL 16 server hosting 5 strictly isolated databases (`user_db`, `product_db`, `order_db`, `payment_db`, `notification_db`) with `REVOKE CONNECT ON DATABASE ... FROM PUBLIC`, and use a database-backed `OrderOutboxEvent` table processed by a K8s `CronJob` / Compose lightweight worker instead of adding Redis + Celery + 5 physical Postgres instances.
- **Rationale:** Local university defense hardware (Docker Desktop / Minikube VM ~2 GiB RAM) cannot reliably host 5 separate Postgres instances plus Redis + Celery workers without OOM kills. Logical DB-per-service ownership with enforced `REVOKE CONNECT` preserves strict microservice data boundaries (zero cross-DB foreign keys or joins) while staying deterministic and lightweight.

### 2.3 Antislop Design Read & Visual Direction (R-37 & R-23)
Derived strictly as data from `apps/web/docs/BRAND_DOCUMENTATION.md`:
- **Storefront (`apps/web`):** Reading this as a conscious minimalist apparel storefront for urban Cambodian shoppers, in a **Warm Earth Minimalist Editorial** style (`#FAFAF8` canvas, `#1A1A1A` charcoal ink, `#A35C49` terracotta accent, `#2B5B3C` sage forest success), dial **ENERGY 2 / RHYTHM 2 / MOTION 2**.
- **Admin Portal (`apps/admin`):** Reading this as an internal e-commerce operations and dispatch console for store staff, in a restrained high-contrast utilitarian style, dial **ENERGY 1 / RHYTHM 1 / MOTION 1**.
- **Asset & Honesty Policy (R-17, R-18, R-23, R-36, R-38):** Zero new logos, avatars, testimonials, or synthetic charts will be generated. All fabricated statistics, fictional customer quotes, and hardcoded demo orders are removed or replaced with live database aggregates.

---

## 3. Target System & Saga Architecture

```mermaid
flowchart LR
    Customer["Customer / Guest / Rider<br/>(apps/web :3000 / :30000)"] --> Gateway["Nginx API Gateway<br/>(:80 / :30080 + X-Request-ID)"]
    Admin["Admin Operator<br/>(apps/admin :3001 / :30001)"] --> Gateway

    Gateway -->|"/api/v1/auth, /users, /addresses"| UserSvc["user-service<br/>JWT access/refresh, OAuth,<br/>Password Change/Reset"]
    Gateway -->|"/api/v1/catalog, /inventory"| ProdSvc["product-service<br/>Catalog, Row-Locked Reservations,<br/>Extend/Confirm/Release, Paginated Inventory"]
    Gateway -->|"/api/v1/cart, /orders"| OrderSvc["order-service<br/>Cart Sync, Checkout, Self-Cancel, RMA,<br/>Couriers, Rider POD, OrderOutboxEvent"]
    Gateway -->|"/api/v1/payments"| PaySvc["payment-service<br/>Bakong OpenAPI MD5, Refresh+Extend Saga,<br/>Internal Refund API"]
    Gateway -->|"/api/v1/notifications"| NotifSvc["notification-service<br/>Idempotent ADMIN_IN_APP, Telegram, SMTP"]

    OrderSvc -->|"Reserve / Extend / Confirm / Restock"| ProdSvc
    PaySvc -->|"Extend Reservation on QR Refresh"| OrderSvc
    PaySvc -->|"Payment Settled -> PAID"| OrderSvc
    OrderSvc -->|"Cancel / RMA -> Internal Refund"| PaySvc
    UserSvc -->|"Password Reset Email"| NotifSvc
    OrderSvc -->|"Outbox Worker / K8s CronJob"| NotifSvc
```

### 3.1 Fixed KHQR Refresh + Stock Reservation Saga

```mermaid
sequenceDiagram
    participant W as apps/web (KhqrModal)
    participant P as payment-service
    participant O as order-service
    participant I as product-service

    W->>P: POST /api/v1/payments/{id}/refresh/ (Bearer or X-Order-Token)
    P->>O: POST /internal/orders/{order_id}/extend-reservation/ {ttl_minutes: 15}
    O->>I: POST /internal/inventory/reservations/{res_id}/extend/ {ttl_minutes: 15}
    alt Reservation still PENDING (or re-reservable)
        I-->>O: 200 OK {expires_at: T+15m}
        O-->>P: 200 OK {reservation_id, expires_at}
        P->>P: Rotate KHQR payload + MD5 + expires_at=T+15m
        P-->>W: 200 OK {khqr_payload, expires_at}
    else Stock depleted / reservation permanently expired
        I-->>O: 409 RESERVATION_EXPIRED
        O-->>P: 409 STOCK_UNAVAILABLE
        P-->>W: 409 STOCK_UNAVAILABLE (Prompt customer to return to bag)
    end
```

---

## 4. Detailed Component Design by Wave

### Wave 1: P0 Demo Blockers, Security & Antislop Hard Gate (Tasks 93 to 99)

1. **Shared JWT Hardening & `py-common` Alignment (Task 93):**
   - Reject any JWT whose `token_type != "access"` inside `decode_bearer_payload()` (`product-service`, `order-service`, `notification-service`), `get_current_user_id()` (`order-service/apps/cart/views.py`), and `_decode_jwt_payload()` (`payment-service/apps/payments/views.py`).
   - Add `[tool.pytest.ini_options] pythonpath = ["."]` to `packages/py-common/pyproject.toml` and align `py_common.khqr` with `payment-service` (Tag 29 subtag `02`, MCC `5999`, Tag 99 timestamp, `generate_khqr_md5`).
   - Set `PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']` when `is_test` is True in `user-service/config/settings.py` so `pytest` runs in under 5 seconds instead of 120+ seconds.
2. **KHQR Refresh vs Stock Reservation Saga (Task 94):**
   - `product-service`: Add `ReservationService.extend_reservation(reservation_id, ttl_minutes=15)` and `POST /internal/inventory/reservations/<uuid:reservation_id>/extend/` (`IsInternalService`). Extends `expires_at` when `PENDING` and unexpired; returns `409 RESERVATION_EXPIRED` when already expired/released.
   - `order-service`: Add `ProductServiceClient.extend_reservation()` and `POST /internal/orders/<uuid:order_id>/extend-reservation/` (`IsInternalService`). If the original reservation expired and order is still `PENDING`/`UNPAID`, atomically attempts to create a fresh reservation for the order's items and updates `order.stock_reservation_id`; returns `409 STOCK_UNAVAILABLE` if stock is gone.
   - `payment-service`: Call `OrderServiceClient.extend_order_reservation()` inside `PaymentRefreshView` before rotating KHQR; enforce expiry check in demo `PaymentVerifyView`; raise `BakongProviderError` on HTTP `401`/`403`/`429` in `BakongOpenAPIProvider.check_transaction_by_md5()`.
3. **Order <-> Shipment Sync, `Order.payment_method`, Rider Tokenized Detail & Real Analytics (Task 95):**
   - Add `payment_method = models.CharField(max_length=20, choices=(('KHQR','KHQR'),('COD','COD'),('CARD','CARD')), default='KHQR')` to `Order` and `product_thumbnail = models.CharField(max_length=500, blank=True)` to `OrderItem` (populated from `product-service` reservation response or cart payload).
   - COD checkout sets `order.status = 'CONFIRMED'` (matching `FulfillmentService` timeline `"COD Order Confirmed"` with real `occurred_at=now`, never `now - 5m`).
   - Sync `DeliveryShipment` + `DeliveryTimelineEvent` whenever `AdminOrderStatusUpdateView` transitions `order.status` to `SHIPPED` (`OUT_FOR_DELIVERY`), `DELIVERED` (`DELIVERED` + `delivered_at`), or `CANCELLED` (`RETURNED`). Pass actual `order.payment_method` to `notify_admin_new_order` and replace the em dash in notification subject with `":"`.
   - Upgrade `PublicDeliveryTrackingView`: return sanitized `PublicDeliveryShipmentSerializer` for anonymous callers, and full `DeliveryShipmentSerializer` (with `recipient_name`, `recipient_phone`, `destination_address`, `delivery_otp` masked/status) ONLY when a valid `X-Rider-Token` header or staff JWT is presented.
   - Upgrade `AdminDashboardStatsView` to return real `sales_series: { "7d": [...], "30d": [...], "90d": [...] }` computed via Django ORM `TruncDate` over paid/non-cancelled orders, plus `pending_fulfillment_count` covering `PENDING` (COD) / `CONFIRMED` / `PROCESSING`.
4. **Storefront P0 & Antislop Fixes (Tasks 96 to 97):**
   - Define `--color-forest: var(--sage-forest);` in `apps/web/app/globals.css` (and migrate `bg-forest` usages to semantic tokens).
   - Remove the `!user` redirect wall on `apps/web/app/checkout/page.tsx` so guests can complete checkout seamlessly and store `guest_access_token` in session storage for `/invoice/[orderId]?token=...`.
   - Track active `pendingCheckoutOrder` state on `/checkout` so closing and reopening `KhqrModal` reuses the existing payment/order instead of creating duplicates; remove duplicate `serverError` box and em dash on submit CTA.
   - Add `Escape` key handler and `"Clothes Apparel Co"` merchant fallback to `KhqrModal.tsx`.
   - Fix `OrderHistoryTab.tsx` (remove `DEMO_ORDERS` injection, add `SHIPPED`/`CANCELLED` status badges, render real `product_thumbnail`, add "Pay with KHQR" resume action for unpaid KHQR orders); fix `InvoiceClient.tsx` to display exact `UNPAID`/`PAID`/`REFUNDED`/`CANCELLED` status; store & auto-refresh JWT `refresh` token in `AuthContext.tsx` and remove offline mock fallbacks (`mock-google-jwt-*` and silent demo fallback); align `apps/web/lib/apiClient.ts` default fallback to `http://127.0.0.1/api/v1`.
   - Fix all broken links and Antislop violations across `Header.tsx`, `Footer.tsx`, `NewsletterForm.tsx`, `AddToCartButton.tsx`, `apps/web/app/page.tsx`, and `apps/web/app/products/[id]/page.tsx`: `/catalog?dept=shoes`, `/#pieces`, denim filter, real `allProducts` department counts, remove fictional customer reviews and nonexistent `WELCOME10` code, add interactive Size Guide modal (closable with Escape), fix Telegram URL via `NEXT_PUBLIC_TELEGRAM_URL`, remove unverified `"Authentic NBC Bakong Partner"` claim, and eliminate all UI em dashes.
5. **Admin Portal P0 & Antislop Fixes (Task 98):**
   - Fix `apps/admin/app/orders/page.tsx` payment filter options to `ALL`, `UNPAID`, `PAID`, `REFUNDED`; hide `"Mark Payment Paid"` on `CANCELLED` orders in `apps/admin/app/orders/[orderNumber]/page.tsx`.
   - Add `limit`/`offset` pagination to `product-service` `AdminInventoryListView` and read `useSearchParams().get("search")` in `apps/admin/app/inventory/page.tsx`.
   - Wire `SalesTrajectoryChart.tsx` to real `stats.sales_series` from `order-service` (with honest empty state when 0 orders exist); remove hardcoded `+5.8%` / `92.4% of goal` strings from `apps/admin/app/page.tsx`.
   - Wire `AdminHeader.tsx` `⌘K` search input to submit/navigate (`/orders?search=...`, `/inventory?search=...`, or quick command menu) and fix the Gateway Connected badge to emerald green displaying the active gateway host/port dynamically.
   - Gate `apps/admin/app/login/page.tsx` credential pre-fill behind `process.env.NODE_ENV !== "production"` and replace `"Design Tokens Normalized"` footer copy.
6. **Rider Portal Crash Fix & Delivery Completion + POD (Task 99):**
   - Add `delivery_otp` (auto-generated 6-digit code), `proof_photo_url`, and `failure_reason` to `DeliveryShipment`.
   - Extend `RiderLocationUpdateView` (or add `PATCH /api/v1/orders/tracking/<tracking_number>/status/` authorized by `X-Rider-Token` or staff JWT) to accept `status` (`PICKED_UP`, `OUT_FOR_DELIVERY`, `DELIVERED`, `FAILED_ATTEMPT`), requiring valid `delivery_otp` or `proof_photo_url` for `DELIVERED` and syncing `order.status` + `DeliveryTimelineEvent`.
   - Fix `apps/web/app/rider/[trackingNumber]/page.tsx` to pass `X-Rider-Token` when loading shipment details, null-guard `recipientPhone`, fix button styling, and add **Mark Delivered (with OTP/Photo Proof)** and **Report Failed Attempt** controls.

### Wave 2: Missing Core E-Commerce Workflows (Tasks 100 to 105)

1. **`user-service` Password Change & Reset (Task 100):** `PasswordResetToken` model (SHA-256 hash, 15-min TTL, single-use `select_for_update`), `POST /api/v1/auth/password/change/`, `POST /api/v1/auth/password/reset-request/` (anti-enumeration `200 OK` + `notification-service` email dispatch), and `POST /api/v1/auth/password/reset-confirm/`.
2. **`payment-service` Internal Refund API (Task 101):** Add `refunded_amount_usd`, `refund_reference`, `refunded_at` to `Payment`; expose `POST /internal/payments/order/<uuid:order_id>/refund/` (`IsInternalService`) transitioning `COMPLETED` -> `REFUNDED` idempotently and logging `PaymentTransaction(action='REFUND_COMPLETED')`; add `PaymentServiceClient.refund_order()` in `order-service`.
3. **`order-service` Customer Self-Cancel & Returns/RMA (Task 102):**
   - `POST /api/v1/orders/<order_number>/cancel/` (owner JWT or `X-Order-Token`): allowed only for `PENDING`/`CONFIRMED`/`PROCESSING`; atomically cancels order + shipment, releases/restocks inventory (`allow_restock_confirmed=True`), triggers payment refund if `PAID`, and enqueues outbox events.
   - `ReturnRequest` model (`REQUESTED`, `APPROVED`, `RECEIVED`, `REFUNDED`, `REJECTED`), customer `POST /api/v1/orders/<order_number>/returns/` (for `DELIVERED` orders), and Admin `GET /api/v1/orders/admin/returns/` + `PATCH /api/v1/orders/admin/returns/<uuid:id>/` (restock + refund on `REFUNDED`).
4. **`order-service` Persistent Couriers & Transactional Outbox (Task 103):**
   - `Courier` model (`courier_code`, `name`, `phone`, `vehicle_type`, `plate_number`, `current_lat`, `current_lng`, `battery_percent`, `is_active`), nullable FK on `DeliveryShipment`, and admin endpoints `GET/POST /api/v1/orders/admin/couriers/` + `POST /api/v1/orders/admin/dispatch/assign/`.
   - `OrderOutboxEvent` model written inside `transaction.atomic()` for `NEW_ORDER_COD`, `NEW_ORDER_PLACED`, `ORDER_PAID`, `ORDER_SHIPPED`, `ORDER_DELIVERED`, `ORDER_CANCELLED`, `ORDER_REFUNDED`; idempotent `python manage.py process_outbox` command with exponential backoff.
5. **Frontend Cutover (Tasks 104 to 105):**
   - `apps/web`: Real `SecurityTab`, `/forgot-password` and `/reset-password` pages, Customer Cancel & Request Return modals in `OrderHistoryTab`, and authenticated `CartContext` <-> `/api/v1/cart/` background sync (making the backend Cart microservice active end-to-end).
   - `apps/admin`: Replace `INITIAL_COURIERS` in `dispatch/page.tsx` with live `/api/v1/orders/admin/couriers/`, fix pending orders queue (`PENDING`/`CONFIRMED`/`PROCESSING`), and add Returns/RMA review controls on `/orders` (or `/orders/returns`).

### Wave 3: Docker Compose + Kubernetes Parity & Hardening (Tasks 106 to 109)

1. **Kubernetes Config, Gateway CORS & Secrets Parity (Task 106):**
   - Add CORS + `OPTIONS -> 204` to `gateway-nginx-configmap.yaml`.
   - Sync `services-config.yaml` and `deployments/{web,admin,payment-service,notification-service,order-service}.yaml` with all PR #30 to #32 env vars and optional secret bindings (`BAKONG_API_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `SMTP_USER`, `SMTP_PASSWORD`).
   - Replace committed plaintext credentials in `base/secrets/services-secrets.yaml` with a clean `services-secrets.example.yaml` template + local overlay/script secret sync (`k8s-deploy.{ps1,sh}`), and add `cronjobs/process-order-outbox.yaml`.
2. **Kubernetes Resilience & Zero-Trust Posture (Task 107):**
   - Add lightweight `GET /api/health` Route Handlers to `apps/web` and `apps/admin` and switch K8s liveness/readiness probes from `/` to `/api/health`.
   - Switch stateless deployments from `Recreate` to `RollingUpdate`, add pod/container `securityContext` (`runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`), add `NetworkPolicy` manifests (postgres only accepts service pods; internal ports restricted), add `HPA` + `PodDisruptionBudget` manifests, and add `REVOKE CONNECT ON DATABASE ... FROM PUBLIC` in `01-init-databases.sql`.
3. **Docker Compose Parity & Dynamic Nginx DNS (Task 108):**
   - Add lightweight `reservation-reaper` and `outbox-worker` background services to `docker-compose.yml`, align bind-mount/demo-flag defaults (`NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=${NEXT_PUBLIC_ALLOW_DEMO_PAYMENT:-true}` in dev `.env.example`, `false` in production `Dockerfile`), switch `nginx.conf` to variable-based `proxy_pass` so Docker embedded DNS `127.0.0.11` actually re-resolves restarted containers, and align `scripts/k8s-build-images.{ps1,sh}` + `scripts/k8s-deploy.{ps1,sh}`.
4. **One-Command Idempotent Demo Bootstrap (Task 109):**
   - Fix `seed_users.py` in-place `.pop()` mutation bug, consolidate duplicate `seed_catalog.py`/`seed_products.py`, add `seed_couriers` management command, and build `scripts/bootstrap-demo.{ps1,sh}` supporting both `compose` and `k8s` targets.

### Wave 4: Observability, CI/CD Gates & Release Readiness (Tasks 110 to 112)

1. **Observability & Operations Runbook (Task 110):** Propagate `X-Request-ID` in Nginx (`nginx.conf` + `gateway-nginx-configmap.yaml`), add `RequestIDMiddleware` + JSON structured log formatter across all 5 services, and add `scripts/backup-postgres.{ps1,sh}` + `scripts/restore-postgres.{ps1,sh}`.
2. **DevSecOps CI/CD Upgrades (Task 111):** Add PostgreSQL 16 integration test job + `packages/py-common` pytest job to `backend-tests.yml`, add `kubectl kustomize` + `docker compose config` validation and Trivy image vulnerability scan (`HIGH,CRITICAL`) to `build-images.yml`, and prune unused `bakong-khqr` dependency from `payment-service/requirements.txt`.
3. **Repo Hygiene, Antislop Delivery Gate & `main` Release (Task 112):** Remove tracked `apps/web/package-lock.json`, add MIT `LICENSE`, align `README.md` (Django 6.1+, Gateway port 80/30080, namespace `ecommerce-microservices`, ADR-001), execute full Gates 1 to 4 + Antislop Delivery Gate (R-01 to R-40, C-1 to C-5) on both Docker Compose and Kubernetes, and merge `development` into `main`.

---

## 5. Verification & Defense Sign-Off Criteria

Before marking the University Final release complete:
1. **Unit & Integration Tests:** `pnpm typecheck`, `pnpm lint`, `pnpm test`, `pnpm build`, `python scripts/run_all_tests.py` (including `packages/py-common`), Django `makemigrations --check --dry-run` across all 5 services, and Postgres CI job all exit `0`.
2. **DevSecOps & Manifest Validation:** `ruff check`, Gitleaks, `pnpm audit --prod`, `pip-audit`, `docker compose config`, `kubectl kustomize infrastructure/kubernetes/overlays/local`, and Trivy scan pass cleanly.
3. **Live Dual-Runtime Smoke Checks:** One-command `bootstrap-demo` + full Customer (Guest & Auth, COD & KHQR refresh/verify, self-cancel, return request), Rider (GPS + POD OTP delivery), and Admin (live analytics chart, live notifications, persistent courier dispatch, RMA refund, inventory search/pagination) verified on **both Docker Compose and Kubernetes**.
4. **Antislop Delivery Gate:** Recorded PASS/FAIL report covering Blocks 1 to 4 (zero em dashes in UI, zero undefined CSS tokens, zero dead buttons, zero fabricated stats/testimonials, full mobile + keyboard accessibility).
