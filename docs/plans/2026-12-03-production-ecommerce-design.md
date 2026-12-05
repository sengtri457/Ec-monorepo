# Production E-Commerce End-to-End Readiness Design (`ec-monorepo`)

**Date:** 2026-12-03  
**Base Branch:** `development` (`c92990f`)  
**Status:** Proposed for Review (PR before Implementation)

---

## 1. Current State Evaluation (Evidence-First 1–5 Rubric)

Using a calibrated **1–5 production rubric** (*1 = Stub/Missing, 2 = Prototype/Mocked, 3 = Functional Staging MVP, 4 = Production-Grade w/ minor gaps, 5 = Commercial Enterprise Parity*), `ec-monorepo` currently scores **3.08 / 5.00**:

| Dimension | Wt | Observed Codebase Evidence | Score | Priority Improvement |
| :--- | :---: | :--- | :---: | :--- |
| **1. Account, Auth & Security** | 15% | JWT RBAC, IDOR guards, `X-Internal-Service-Key`, Nginx header scrubbing, and Google OAuth work cleanly. However, `apps/web/app/profile/components/SecurityTab.tsx` fakes password changes via `setTimeout`; `backend/services/user-service/apps/accounts/urls.py` lacks password change/reset and email verification; `apps/admin/app/login/page.tsx` prefills demo creds. | **3.5** | Add real password change/reset endpoints and remove client auth mock fallbacks. |
| **2. Catalog, Search & Discovery** | 10% | Normalized `Product`/`ProductVariant`/`ProductImage` (`backend/services/product-service/apps/catalog/models.py`) with DB stock constraints and aligned taxonomy. Missing: customer reviews/ratings, promo/sale pricing, server-backed wishlist (`WishlistClient.tsx` uses `localStorage`), and object-storage media uploads. | **3.0** | Tracked for Phase 3 conversion growth (media upload, reviews, DB wishlist). |
| **3. Cart & Checkout Integrity** | 15% | Server-authoritative prices, atomic stock reservations + K8s reaper CronJob, and `COD` stock confirm guard work cleanly. However, `apps/web/app/checkout/page.tsx` blocks unauthenticated users (`!user`) despite backend `guest_access_token` support AND catches API errors into fake `localStorage` offline orders. | **3.0** | Remove silent offline fake-order fallback, unlock Guest Checkout UI, and tighten error display. |
| **4. Payments & Settlement** | 15% | EMVCo KHQR payload + CRC-16, fail-closed `ALLOW_DEMO_PAYMENT_VERIFICATION`, and atomic payment-to-order rollback are solid. However, `BAKONG_API_URL`/`BAKONG_API_TOKEN` in `payment-service/config/settings.py` are unused; `"card"` completes immediately without payment; `REFUNDED` status has no refund API. | **2.5** | Implement Bakong NBC OpenAPI MD5 polling + Card gateway adapter + Refund API. |
| **5. Fulfillment & Last-Mile Delivery** | 15% | Auto-shipment creation (`FulfillmentService`), Cambodia geocoding, MapLibre + OSRM routing, and tokenized rider GPS streaming exist. However, `apps/admin/app/dispatch/page.tsx` uses hardcoded `INITIAL_COURIERS` mock simulation instead of DB entities; Rider portal lacks Proof-of-Delivery (OTP/photo). | **3.5** | Persist `Courier` entities + admin dispatch assignment + Proof-of-Delivery enforcement. |
| **6. Post-Purchase, Returns & Notifications** | 10% | Invoice & live tracking UI work end-to-end; `notification-service` has working SMTP & Telegram clients. Missing: customer self-cancel, Return/RMA/refund workflow, async retry queue, and notifications on `COD`, `SHIPPED`, `DELIVERED`, and `CANCELLED`. | **2.0** | Build transactional Outbox notifications + self-serve cancel and RMA/refund flows. |
| **7. Admin Operations & Inventory** | 10% | Catalog/variant CRUD, `StockMovement` ledger, order state updates, cancellation restock, and KPI stats work cleanly. Missing: persistent courier dispatch API, Returns/RMA queue, and staff role UI. | **3.5** | Add Admin courier management & Returns/RMA approval/refund queue. |
| **8. DevSecOps & Observability** | 10% | CI runs Turbo build/lint/typecheck, Ruff, Gitleaks, dependency audits, 164+ unit/E2E tests, Docker Compose, and Kustomize. Missing: Prometheus/OTel metrics/tracing, Sentry, CD automation, and automated DB backups. | **3.5** | Add K8s CronJob outbox processor; queue observability/CD hardening for next wave. |

---

## 2. Architectural Approaches Considered

1. **Approach A — Service-Boundary Outbox + Provider Adapters (Selected):**
   - Keep the existing 5-service Django architecture (`user`, `product`, `order`, `payment`, `notification`).
   - Add a transactional `OrderOutboxEvent` table + idempotent `process_outbox` management command / K8s CronJob for async notifications with exponential backoff (zero Redis/RabbitMQ operational burden).
   - Introduce `PaymentGatewayAdapter` interfaces (`BakongOpenAPIProvider`, `CardPaymentProvider`) behind explicit feature flags (`ALLOW_DEMO_PAYMENT_VERIFICATION` for sandbox/local testing; fail-closed otherwise).
   - Persist `Courier`, `DeliveryShipment` Proof-of-Delivery fields, and `ReturnRequest` inside `order-service`, then cut over critical `apps/web` and `apps/admin` mock fallbacks to real APIs.
2. **Approach B — Full Event Broker (Redis + Celery) Rewrite:**
   - Adds sub-second worker dispatch, but increases infrastructure footprint (Redis HA, Celery workers/beat across services) and local VM memory pressure (`~1.9 GiB` Docker Desktop VM) beyond current traffic requirements.
3. **Approach C — Separate Delivery & RMA Microservices:**
   - Extracts `delivery-service` and `returns-service` into new repositories/containers, adding cross-DB orchestration complexity for little benefit over keeping them inside `order-service`.

---

## 3. End-to-End Production Workflow Architecture

```mermaid
flowchart LR
    Cust["Customer (Auth / Guest)"] --> UserSvc["user-service<br/>Login, OAuth, Password Change/Reset"]
    Cust --> OrderSvc["order-service<br/>Checkout, Cancel, ReturnRequest, Courier/POD"]
    Cust --> PaySvc["payment-service<br/>Bakong MD5, Card Gateway, Webhooks, Refunds"]
    OrderSvc -->|"Atomic Reserve / Confirm / Restock"| ProdSvc["product-service<br/>Catalog, StockReservations, StockMovement"]
    PaySvc -->|"Payment Settled -> PAID"| OrderSvc
    OrderSvc -->|"Cancel / RMA Refund"| PaySvc
    UserSvc -->|"Reset OTP / Email"| NotifSvc["notification-service<br/>SMTP + Telegram (Idempotent)"]
    OrderSvc -->|"OrderOutboxEvent -> CronJob Worker"| NotifSvc
    Admin["Admin Dashboard"] --> OrderSvc
    Admin --> ProdSvc
    Rider["Courier Rider Portal"] -->|"rider_token + GPS + POD OTP/Photo"| OrderSvc
```

---

## 4. Component Design — Wave 1 (Backend Production Foundation)

### 4.1 `user-service` — Password Change & Reset Lifecycle
- **Model (`apps/accounts/models.py`):**
  - `PasswordResetToken`: `id (UUID)`, `user (FK)`, `token_hash (CharField(64), db_index=True)` (SHA-256 of opaque URL-safe token), `expires_at (DateTimeField)`, `used_at (DateTimeField, null=True)`, `created_at`.
- **Endpoints (`apps/accounts/urls.py`):**
  - `POST /api/v1/auth/password/change/` (authenticated user): validates `current_password`, checks `len(new_password) >= 8`, saves hashed password via `user.set_password()`.
  - `POST /api/v1/auth/password/reset-request/` (throttled `AllowAny`): accepts `{ "email": "..." }`, generates a 15-minute reset token if an active user exists, dispatches reset link/code via `notification-service` (`X-Internal-Service-Key`), and always returns `200 OK` with a generic response to prevent account enumeration.
  - `POST /api/v1/auth/password/reset-confirm/` (`AllowAny`): atomically (`select_for_update`) validates unconsumed, unexpired `token_hash`, updates `user.set_password()`, and stamps `used_at`.

### 4.2 `payment-service` — Bakong NBC OpenAPI, Card Adapter & Refunds
- **Schema (`apps/payments/models.py`):**
  - Add `provider_reference (CharField(150), blank=True)`, `refunded_amount_usd (DecimalField, default=0.00)`, `refund_reference (CharField(120), blank=True)`, `refunded_at (DateTimeField, null=True)`.
- **Provider Adapters (`apps/payments/providers/`):**
  - `BakongOpenAPIProvider.verify_by_md5(md5)`: calls `POST {BAKONG_API_URL}/check_transaction_by_md5` with `Authorization: Bearer {BAKONG_API_TOKEN}`. When `BAKONG_API_TOKEN` is unset: executes demo verification **only** if `ALLOW_DEMO_PAYMENT_VERIFICATION=True`; otherwise fails closed with HTTP `503 PROVIDER_NOT_CONFIGURED`.
  - `CardPaymentProvider`: abstracts Stripe PaymentIntent / ABA PayWay checkout session creation; `POST /api/v1/payments/webhooks/card/` verifies HMAC webhook signature and invokes `_complete_payment_and_notify()`.
- **Refund API:**
  - `POST /internal/payments/<uuid:id>/refund/` (`IsInternalService`): idempotently transitions `COMPLETED` -> `REFUNDED`, records `PaymentTransaction(action='REFUND_COMPLETED')`, invokes provider refund when live credentials exist, and rejects refunding `PENDING`/`FAILED` payments (`400`).

### 4.3 `order-service` — Outbox, Cancel, Returns/RMA, Couriers & Proof-of-Delivery
- **Transactional Outbox (`OrderOutboxEvent`):**
  - Fields: `id (UUID)`, `aggregate_type`, `aggregate_id`, `event_type` (`ORDER_PLACED_COD`, `ORDER_PAID`, `ORDER_SHIPPED`, `ORDER_DELIVERED`, `ORDER_CANCELLED`, `ORDER_REFUNDED`), `payload (JSONField)`, `status` (`PENDING`, `SENT`, `FAILED`), `attempts (PositiveIntegerField)`, `next_retry_at (DateTimeField)`, `last_error (TextField)`.
  - Written inside the same `transaction.atomic()` block as order/shipment/return mutations; processed idempotently by `python manage.py process_outbox` (+ Kustomize CronJob `infrastructure/kubernetes/base/cronjobs/process-order-outbox.yaml`).
- **Customer Self-Cancel (`POST /api/v1/orders/<order_number>/cancel/`):**
  - Requires JWT owner (`user_id == order.user_id`) or matching `X-Order-Token`.
  - Allowed only for `PENDING`, `CONFIRMED`, or `PROCESSING` (blocked once `SHIPPED`/`DELIVERED`/`CANCELLED` -> `400`).
  - Atomically cancels order + shipment (`RETURNED` if created), calls `ProductServiceClient.release_stock(reservation_id, allow_restock_confirmed=True)`, calls `PaymentServiceClient.refund_payment(order_id)` when `payment_status == 'PAID'`, and enqueues `ORDER_CANCELLED` (+ `ORDER_REFUNDED` if paid).
- **Returns / RMA (`ReturnRequest` model & endpoints):**
  - Fields: `id (UUID)`, `order (FK)`, `reason (TextField)`, `status` (`REQUESTED`, `APPROVED`, `RECEIVED`, `REFUNDED`, `REJECTED`), `refund_amount_usd`, `admin_notes`, `restocked_at`, `refunded_at`.
  - `POST /api/v1/orders/<order_number>/returns/`: allowed when `order.status == 'DELIVERED'` and no active open `ReturnRequest` exists.
  - `GET /api/v1/orders/admin/returns/` & `PATCH /api/v1/orders/admin/returns/<uuid:id>/` (`IsAdminOrStaffUser`): on transition to `REFUNDED`, calls `ProductServiceClient.release_stock(..., allow_restock_confirmed=True)`, calls `PaymentServiceClient.refund_payment(...)`, updates `order.payment_status = 'REFUNDED'`, and enqueues `ORDER_REFUNDED`.
- **Persistent `Courier` & Proof-of-Delivery:**
  - `Courier` model: `courier_code (unique)`, `name`, `phone`, `vehicle_type` (`SCOOTER`/`VAN`), `plate_number`, `current_lat`, `current_lng`, `battery_percent`, `is_active`.
  - `DeliveryShipment`: add nullable `courier (FK -> Courier)`, `delivery_otp (CharField(10))` (auto-generated 4-6 digit code), `proof_photo_url (CharField(500))`, `delivered_at (DateTimeField)`.
  - Admin endpoints `/api/v1/orders/admin/couriers/` and `/api/v1/orders/admin/dispatch/assign/` persist assignments and enqueue `ORDER_SHIPPED`.
  - `RiderLocationUpdateView`: when transitioning shipment to `DELIVERED`, requires valid `delivery_otp` match OR non-empty `proof_photo_url`, stamps `delivered_at`, and enqueues `ORDER_DELIVERED`.

### 4.4 `notification-service` — Deduplication & Lifecycle Templates
- Add unique nullable `idempotency_key (CharField(128))` to `Notification`; duplicate `POST /internal/notifications/` calls return existing record (`200 OK`) instead of re-sending.
- Add structured template builders for `ORDER_PLACED_COD`, `ORDER_PAID`, `ORDER_SHIPPED`, `ORDER_DELIVERED`, `ORDER_CANCELLED`, `ORDER_REFUNDED`, and `PASSWORD_RESET`.

---

## 5. Component Design — Wave 2 (Critical Frontend & Admin Cutover)

1. **`apps/web` (`SecurityTab`, `/forgot-password`, `/reset-password`):** Replace `setTimeout` password mock with real `user-service` API calls and clear inline validation/errors.
2. **`apps/web` (`checkout/page.tsx`, `AuthContext.tsx`):**
   - Remove offline fake-order creation inside checkout `catch` block; display actionable error + stock retry banner.
   - Remove `!user` redirect wall on `/checkout`; support guest email/phone/shipping checkout storing `guest_access_token` in session state for `/invoice/[orderId]` & tracking.
   - Require Card payment gateway confirmation before marking card orders complete; remove silent demo fallback inside `AuthContext`.
3. **`apps/web` (`OrderHistoryTab.tsx`, `/tracking/[trackingNumber]`, `/rider/[trackingNumber]`):**
   - Add customer **Cancel Order** and **Request Return** modals wired to `order-service`.
   - Gate `DEMO_ORDERS` behind explicit `NEXT_PUBLIC_ALLOW_DEMO_FALLBACK=true` instead of hiding backend errors.
   - Update Rider portal to capture `delivery_otp` or `proof_photo_url` before submitting `DELIVERED`.
4. **`apps/admin` (`dispatch/page.tsx`, `orders/`):**
   - Replace hardcoded `INITIAL_COURIERS` with live `/api/v1/orders/admin/couriers/` + real dispatch assignment persistence.
   - Add Returns/RMA review controls (`Approve` / `Mark Received & Refund` / `Reject`).

---

## 6. Verification & Sign-Off Criteria

- Every Wave 1 and Wave 2 task follows strict **TDD** (`pytest` / `vitest`), followed by `makemigrations --check --dry-run`, Ruff lint, Gitleaks secret scan, Turbo `typecheck` / `lint` / `test` / `build`, live Docker Compose gateway verification, and Chromium Gate 4 UI E2E checks across Storefront (`:3000`) and Admin (`:3001`).
