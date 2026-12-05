# Production E-Commerce Launch Readiness Implementation Plan

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Goal:** Close real-world production gaps across `ec-monorepo` in two waves — Wave 1 builds real backend auth recovery, Bakong/Card settlement & refund adapters, customer self-cancel, Return/RMA workflows, persistent Couriers + Proof-of-Delivery, and PostgreSQL Outbox notifications; Wave 2 replaces frontend/admin offline mocks (`SecurityTab`, `checkout`, `dispatch`) with real API integration and unlocks guest checkout.

**Architecture:** Preserve the 5-microservice Django boundary (`user-service`, `product-service`, `order-service`, `payment-service`, `notification-service`) fronted by Nginx API Gateway and two Next.js apps (`web`, `admin`). Use PostgreSQL `OrderOutboxEvent` + idempotent `process_outbox` worker/CronJob for reliable async lifecycle notifications and provider-adapter interfaces behind explicit sandbox feature flags for Bakong NBC and Card gateways.

**Tech Stack:** Django 6.1, Django REST Framework, PostgreSQL 16, Next.js 16 (App Router / TypeScript), Vitest, Pytest, Docker Compose, Kustomize.

**Design Doc:** `docs/plans/2026-12-03-production-ecommerce-design.md`

---

## Wave 1: Backend Production Foundation

### Task 69: `user-service` Change Password & Password Reset Token Flow

**Files:**
- Modify: `backend/services/user-service/apps/accounts/models.py`
- Modify: `backend/services/user-service/apps/accounts/serializers.py`
- Modify: `backend/services/user-service/apps/accounts/views.py`
- Modify: `backend/services/user-service/apps/accounts/urls.py`
- Create migration: `backend/services/user-service/apps/accounts/migrations/0002_passwordresettoken.py`
- Modify: `backend/services/user-service/tests/test_user_service.py`

**Step 1: Write the failing tests**

```python
@patch("apps.accounts.client.NotificationServiceClient.send_password_reset")
def test_password_change_and_reset_lifecycle(mock_notify, auth_client, api_client):
    client, user = auth_client
    res_bad = client.post("/api/v1/auth/password/change/", {
        "current_password": "wrong",
        "new_password": "NewStrongPassword99!",
    }, format="json")
    assert res_bad.status_code == status.HTTP_400_BAD_REQUEST

    res_ok = client.post("/api/v1/auth/password/change/", {
        "current_password": "password123",
        "new_password": "NewStrongPassword99!",
    }, format="json")
    assert res_ok.status_code == status.HTTP_200_OK
    user.refresh_from_db()
    assert user.check_password("NewStrongPassword99!")
```

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/user-service; python -m pytest tests/test_user_service.py -k password -v; Pop-Location`
Expected: FAIL with `404 Not Found` for `/api/v1/auth/password/change/`.

**Step 3: Write minimal implementation**
- Add `PasswordResetToken` (`user`, `token_hash`, `expires_at`, `used_at`) in `models.py` and generate migration (`makemigrations`).
- Add `ChangePasswordSerializer`, `PasswordResetRequestSerializer`, and `PasswordResetConfirmSerializer` in `serializers.py`.
- Implement `ChangePasswordView`, `PasswordResetRequestView` (always returns generic `200`, generates SHA-256 hashed 15m token, dispatches via `notification-service`), and `PasswordResetConfirmView` (`select_for_update` atomic consume + `user.set_password()`).
- Register routes `/api/v1/auth/password/change/`, `/api/v1/auth/password/reset-request/`, `/api/v1/auth/password/reset-confirm/`.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/user-service; python -m pytest -v; Pop-Location`
Expected: PASS (all existing + new password tests green).

**Step 5: Commit**

```bash
git add backend/services/user-service
git commit -m "feat(user-service): add password change and tokenized password reset endpoints"
```

---

### Task 70: `notification-service` Idempotency Key & Lifecycle Event Templates

**Files:**
- Modify: `backend/services/notification-service/apps/notifications/models.py`
- Modify: `backend/services/notification-service/apps/notifications/serializers.py`
- Modify: `backend/services/notification-service/apps/notifications/views.py`
- Create migration: `backend/services/notification-service/apps/notifications/migrations/0002_notification_idempotency_key.py`
- Modify: `backend/services/notification-service/tests/test_notification_service.py`

**Step 1: Write the failing test**

```python
def test_internal_notification_deduplicates_by_idempotency_key(api_client):
    payload = {
        "order_id": "11111111-1111-1111-1111-111111111111",
        "channel": "EMAIL",
        "recipient": "buyer@example.com",
        "event_type": "ORDER_SHIPPED",
        "idempotency_key": "order-shipped-0001",  # gitleaks:allow
        "subject": "Order Shipped",
        "message": "Your parcel is on the way.",
    }
    r1 = api_client.post("/internal/notifications/", payload, format="json", HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026")
    r2 = api_client.post("/internal/notifications/", payload, format="json", HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026")
    assert r1.status_code == status.HTTP_201_CREATED
    assert r2.status_code == status.HTTP_200_OK
    assert r1.json()["id"] == r2.json()["id"]
    assert Notification.objects.filter(idempotency_key="order-shipped-0001").count() == 1  # gitleaks:allow
```

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/notification-service; python -m pytest -v; Pop-Location`
Expected: FAIL because `idempotency_key` does not exist on `Notification`.

**Step 3: Write minimal implementation**
- Add `idempotency_key = models.CharField(max_length=128, unique=True, null=True, blank=True)` and `event_type = models.CharField(max_length=40, blank=True)` to `Notification` + generate migration.
- Update `CreateNotificationView` to look up existing records by `idempotency_key` before inserting/dispatching and support default template rendering for `ORDER_PLACED_COD`, `ORDER_PAID`, `ORDER_SHIPPED`, `ORDER_DELIVERED`, `ORDER_CANCELLED`, `ORDER_REFUNDED`, and `PASSWORD_RESET`.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/notification-service; python -m pytest -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/notification-service
git commit -m "feat(notification-service): add idempotency_key deduplication and lifecycle templates"
```

---

### Task 71: `payment-service` Bakong NBC OpenAPI & Card Gateway Adapters

**Files:**
- Create: `backend/services/payment-service/apps/payments/providers.py`
- Modify: `backend/services/payment-service/apps/payments/models.py`
- Modify: `backend/services/payment-service/apps/payments/views.py`
- Modify: `backend/services/payment-service/apps/payments/urls.py`
- Create migration: `backend/services/payment-service/apps/payments/migrations/0002_payment_provider_and_refund_fields.py`
- Modify: `backend/services/payment-service/tests/test_payment_service.py`

**Step 1: Write the failing tests**
- Add unit tests in `test_payment_service.py`:
  1. When `BAKONG_API_TOKEN` is set, `PaymentVerifyView` calls `{BAKONG_API_URL}/check_transaction_by_md5`; settles on `responseCode == 0`, returns `400 PAYMENT_NOT_SETTLED` if unpaid, and fails closed `503 PROVIDER_NOT_CONFIGURED` when `DEBUG=False`, `ALLOW_DEMO_PAYMENT_VERIFICATION=False`, and `BAKONG_API_TOKEN` is empty.
  2. `POST /api/v1/payments/webhooks/card/` validates HMAC signature (`X-Card-Signature`), rejects bad signatures with `403`, and completes pending `CARD` payment + notifies `order-service` on valid signature.

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/payment-service; python -m pytest -k "bakong_openapi or card_webhook" -v; Pop-Location`
Expected: FAIL (`ModuleNotFoundError` / `404 Not Found`).

**Step 3: Write minimal implementation**
- Add `provider_reference`, `refunded_amount_usd`, `refund_reference`, `refunded_at` fields on `Payment` + migration.
- Create `apps/payments/providers.py` with `BakongOpenAPIProvider.check_md5(md5)` and `CardGatewayProvider.verify_webhook_signature(raw_body, signature)`.
- Update `PaymentCreateView` (populate `CARD` intent metadata) and `PaymentVerifyView` (prefer `BakongOpenAPIProvider` when `BAKONG_API_TOKEN` configured; demo mode only when `_demo_verification_enabled()`).
- Add `CardWebhookView` at `/api/v1/payments/webhooks/card/`.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/payment-service; python -m pytest -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/payment-service
git commit -m "feat(payment-service): add Bakong OpenAPI check_md5 and signed card webhook adapters"
```

---

### Task 72: `payment-service` Internal Refund Endpoint & `order-service` Client

**Files:**
- Modify: `backend/services/payment-service/apps/payments/views.py`
- Modify: `backend/services/payment-service/apps/payments/urls.py`
- Modify: `backend/services/payment-service/tests/test_payment_service.py`
- Modify: `backend/services/order-service/apps/orders/client.py`

**Step 1: Write the failing test**

```python
def test_internal_refund_completed_payment_is_idempotent(api_client):
    payment = Payment.objects.create(
        order_id=uuid.uuid4(),
        order_number="CLO-REFUND-1",
        payment_method="KHQR",
        amount_usd=Decimal("45.00"),
        status="COMPLETED",
    )
    res1 = api_client.post(
        f"/internal/payments/{payment.id}/refund/",
        {"reason": "Customer cancelled before shipment"},
        format="json",
        HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
    )
    assert res1.status_code == status.HTTP_200_OK
    assert res1.json()["status"] == "REFUNDED"
    res2 = api_client.post(
        f"/internal/payments/{payment.id}/refund/",
        {"reason": "Duplicate retry"},
        format="json",
        HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
    )
    assert res2.status_code == status.HTTP_200_OK
```

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/payment-service; python -m pytest -k refund -v; Pop-Location`
Expected: FAIL (`404 Not Found`).

**Step 3: Write minimal implementation**
- Add `InternalPaymentRefundView` (`IsInternalService`) at `/internal/payments/<uuid:id>/refund/` and `/internal/payments/order/<uuid:order_id>/refund/`. Use `select_for_update()`, validate `COMPLETED` status (reject `PENDING`/`FAILED` with `400`), execute provider refund if live, update `status='REFUNDED'`, `refunded_amount_usd`, `refund_reference`, `refunded_at`, and append `PaymentTransaction(action='REFUND_COMPLETED')`.
- Add `PaymentServiceClient.refund_payment_by_order(order_id, reason)` in `order-service/apps/orders/client.py`.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/payment-service; python -m pytest -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/payment-service backend/services/order-service/apps/orders/client.py
git commit -m "feat(payment-service): add idempotent internal refund endpoint and client helper"
```

---

### Task 73: `order-service` Transactional Outbox & K8s CronJob Worker

**Files:**
- Modify: `backend/services/order-service/apps/orders/models.py`
- Create: `backend/services/order-service/apps/orders/outbox.py`
- Create: `backend/services/order-service/apps/orders/management/commands/process_outbox.py`
- Modify: `backend/services/order-service/apps/orders/views.py`
- Create migration: `backend/services/order-service/apps/orders/migrations/0003_orderoutboxevent.py`
- Create: `infrastructure/kubernetes/base/cronjobs/process-order-outbox.yaml`
- Modify: `infrastructure/kubernetes/base/kustomization.yaml`
- Create: `backend/services/order-service/tests/test_outbox.py`

**Step 1: Write the failing test**
- Write `test_outbox.py` verifying:
  1. `COD` checkout and `PAID` transition create `OrderOutboxEvent` rows (`ORDER_PLACED_COD` / `ORDER_PAID`) inside the DB transaction.
  2. `process_outbox` dispatches `PENDING` events to `notification-service` with `idempotency_key`, marks `SENT` on `200/201`, and schedules exponential backoff (`attempts += 1`, `next_retry_at`) on `503`/timeout, marking `FAILED` at `attempts >= 5`.

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/order-service; python -m pytest tests/test_outbox.py -v; Pop-Location`
Expected: FAIL (`ImportError: OrderOutboxEvent`).

**Step 3: Write minimal implementation**
- Add `OrderOutboxEvent` model + migration, `enqueue_order_event(order, event_type, extra=None)` helper in `outbox.py`, `process_outbox` command, replace direct notification fire-and-forget calls in `views.py` with `enqueue_order_event(...)`, and add `process-order-outbox.yaml` CronJob to Kustomize base.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/order-service; python -m pytest -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service infrastructure/kubernetes/base
git commit -m "feat(order-service): add transactional OrderOutboxEvent and K8s CronJob processor"
```

---

### Task 74: `order-service` Customer Self-Cancel Endpoint

**Files:**
- Modify: `backend/services/order-service/apps/orders/views.py`
- Modify: `backend/services/order-service/apps/orders/urls.py`
- Modify: `backend/services/order-service/tests/test_order_service.py`

**Step 1: Write the failing test**
- Add tests in `test_order_service.py`:
  1. Owner (`Bearer`) or guest (`X-Order-Token`) cancels `PENDING` / `PROCESSING` order -> returns `200`, calls `ProductServiceClient.release_stock(..., allow_restock_confirmed=True)`, calls `PaymentServiceClient.refund_payment_by_order(...)` if `payment_status == 'PAID'`, creates `OrderStatusHistory` + `ORDER_CANCELLED` outbox event.
  2. Attempting to cancel a `SHIPPED` or `DELIVERED` order returns `400 CANNOT_CANCEL_ORDER`; non-owner returns `404` / `403`.

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/order-service; python -m pytest tests/test_order_service.py -k cancel -v; Pop-Location`
Expected: FAIL (`404` route missing).

**Step 3: Write minimal implementation**
- Add `OrderCancelView` at `POST /api/v1/orders/<str:order_number>/cancel/` using existing `_authorize_order_access()` helper (`views.py`), `select_for_update()` locking, fail-closed stock release & refund guard, and outbox event emission.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/order-service; python -m pytest -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service
git commit -m "feat(order-service): add authorized customer order self-cancellation with restock and refund"
```

---

### Task 75: `order-service` Returns / RMA Workflow

**Files:**
- Modify: `backend/services/order-service/apps/orders/models.py`
- Modify: `backend/services/order-service/apps/orders/serializers.py`
- Modify: `backend/services/order-service/apps/orders/views.py`
- Modify: `backend/services/order-service/apps/orders/urls.py`
- Create migration: `backend/services/order-service/apps/orders/migrations/0004_returnrequest.py`
- Create: `backend/services/order-service/tests/test_returns_rma.py`

**Step 1: Write the failing tests**
- Test customer `POST /api/v1/orders/<order_number>/returns/` succeeds (`201`) only for `DELIVERED` orders, blocks duplicate active returns (`400`), and blocks non-owners.
- Test Admin `PATCH /api/v1/orders/admin/returns/<uuid:id>/` transitioning `REQUESTED -> APPROVED -> REFUNDED` triggers `release_stock(..., allow_restock_confirmed=True)`, `refund_payment_by_order(...)`, sets `order.payment_status = 'REFUNDED'`, and enqueues `ORDER_REFUNDED` outbox event.

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/order-service; python -m pytest tests/test_returns_rma.py -v; Pop-Location`
Expected: FAIL (`ImportError` / `404`).

**Step 3: Write minimal implementation**
- Add `ReturnRequest` model (`order`, `reason`, `status`, `refund_amount_usd`, `admin_notes`, `restocked_at`, `refunded_at`) + migration, serializers, `OrderReturnCreateView`, `AdminReturnListView`, and `AdminReturnUpdateView`.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/order-service; python -m pytest -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service
git commit -m "feat(order-service): add ReturnRequest RMA workflow with admin restock and refund"
```

---

### Task 76: `order-service` Persistent `Courier` Model, Dispatch Assignment & Proof-of-Delivery

**Files:**
- Modify: `backend/services/order-service/apps/orders/models.py`
- Modify: `backend/services/order-service/apps/orders/serializers.py`
- Modify: `backend/services/order-service/apps/orders/views.py`
- Modify: `backend/services/order-service/apps/orders/urls.py`
- Create migration: `backend/services/order-service/apps/orders/migrations/0005_courier_and_shipment_pod.py`
- Modify: `backend/services/order-service/apps/orders/tests/test_delivery_api.py`

**Step 1: Write the failing tests**
- Test `GET/POST /api/v1/orders/admin/couriers/` and `POST /api/v1/orders/admin/dispatch/assign/` persist `Courier` assignment to `DeliveryShipment`, advance order status to `SHIPPED`, and emit `ORDER_SHIPPED` outbox event.
- Test `POST /api/v1/orders/tracking/<tracking_number>/location/` transitioning to `DELIVERED` fails with `400 POD_REQUIRED` unless matching `delivery_otp` or valid `proof_photo_url` is provided, and succeeds when valid while emitting `ORDER_DELIVERED`.

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/order-service; python -m pytest apps/orders/tests/test_delivery_api.py -v; Pop-Location`
Expected: FAIL.

**Step 3: Write minimal implementation**
- Add `Courier` model and `DeliveryShipment` fields (`courier`, `delivery_otp`, `proof_photo_url`, `delivered_at`) + migration.
- Implement `AdminCourierListCreateView`, `AdminDispatchAssignView`, and update `RiderLocationUpdateView` POD guard.

**Step 4: Run tests to verify pass**

Run: `Push-Location backend/services/order-service; python -m pytest -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service
git commit -m "feat(order-service): persist Courier fleet, dispatch assignment, and Proof-of-Delivery"
```

---

## Wave 2: Critical Storefront & Admin UI Cutover

### Task 77: `apps/web` API Client Contracts for Auth Recovery, Cancel, Returns & Card Payment

**Files:**
- Modify: `apps/web/types/index.ts`
- Modify: `apps/web/lib/api.ts`
- Modify: `apps/web/__tests__/lib-core.test.ts`

**Step 1: Write the failing tests**
- Add Vitest assertions in `lib-core.test.ts` for `changePassword`, `requestPasswordReset`, `confirmPasswordReset`, `cancelCustomerOrder`, and `requestOrderReturn` endpoint paths/headers (`Authorization` / `X-Order-Token`).

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test`
Expected: FAIL (missing exported functions).

**Step 3: Write minimal implementation**
- Add typed API client functions in `apps/web/lib/api.ts` and `ReturnRequest` interface in `apps/web/types/index.ts`.

**Step 4: Run tests to verify pass**

Run: `pnpm --filter web test && pnpm --filter web typecheck`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/web/types/index.ts apps/web/lib/api.ts apps/web/__tests__/lib-core.test.ts
git commit -m "feat(web): add API clients for password lifecycle, order cancel, and returns"
```

---

### Task 78: `apps/web` Real Change Password & Forgot/Reset Password Pages

**Files:**
- Modify: `apps/web/app/profile/components/SecurityTab.tsx`
- Create: `apps/web/app/forgot-password/page.tsx`
- Create: `apps/web/app/reset-password/page.tsx`
- Modify: `apps/web/app/login/page.tsx` (link to `/forgot-password`)
- Create: `apps/web/__tests__/SecurityTab.test.tsx`

**Step 1: Write the failing test**
- Render `SecurityTab`, submit mismatched/wrong `current_password`, mock rejected `changePassword`, assert real error message appears without fake `"securely updated"` toast.

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test`
Expected: FAIL (`SecurityTab` currently fakes success via `setTimeout`).

**Step 3: Write minimal implementation**
- Remove `setTimeout` stub from `SecurityTab.tsx`; call `changePassword()`. Add `/forgot-password` and `/reset-password` pages and link from `/login`.

**Step 4: Run tests to verify pass**

Run: `pnpm --filter web test && pnpm --filter web typecheck`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/web
git commit -m "feat(web): wire real password change and forgot/reset password screens"
```

---

### Task 79: `apps/web` Remove Offline Checkout Fake Fallback & Unlock Guest Checkout

**Files:**
- Modify: `apps/web/app/checkout/page.tsx`
- Modify: `apps/web/context/AuthContext.tsx`
- Create: `apps/web/__tests__/CheckoutFlow.test.tsx`

**Step 1: Write the failing tests**
- Test that `/checkout` renders for guest shoppers (`user === null`) with guest contact/shipping fields, and when `submitOrderCheckout` throws an error (e.g., `OUT_OF_STOCK`), displays an `alert` error and does **not** save a fake local order or navigate to `/invoice/`.

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test`
Expected: FAIL.

**Step 3: Write minimal implementation**
- Remove the `!user` redirect block in `checkout/page.tsx`; replace the silent `catch` local-order fallback with visible `serverError` feedback; store `guest_access_token` cleanly in `sessionStorage` for `/invoice/[orderId]`; wire `"card"` option to Card gateway confirmation instead of skipping directly to invoice; gate demo offline fallbacks in `AuthContext.tsx` cleanly.

**Step 4: Run tests to verify pass**

Run: `pnpm --filter web test && pnpm --filter web typecheck && pnpm --filter web build`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/web
git commit -m "fix(web): remove offline checkout fallback, unlock guest checkout, and tighten auth mocks"
```

---

### Task 80: `apps/web` Customer Cancel, Return Request & Rider Proof-of-Delivery UI

**Files:**
- Modify: `apps/web/app/profile/components/OrderHistoryTab.tsx`
- Modify: `apps/web/app/rider/[trackingNumber]/page.tsx`
- Create: `apps/web/__tests__/OrderActions.test.tsx`

**Step 1: Write the failing tests**
- Verify `OrderHistoryTab` exposes **Cancel Order** for `PENDING`/`PROCESSING`, **Request Return** for `DELIVERED`, and does not fall back to `DEMO_ORDERS` on backend error unless explicit demo flag is enabled.
- Verify Rider portal requires `delivery_otp` or `proof_photo_url` before marking shipment `DELIVERED`.

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test`
Expected: FAIL.

**Step 3: Write minimal implementation**
- Wire cancel/return modals in `OrderHistoryTab.tsx` and POD inputs in `apps/web/app/rider/[trackingNumber]/page.tsx`.

**Step 4: Run tests to verify pass**

Run: `pnpm --filter web test && pnpm --filter web typecheck`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/web
git commit -m "feat(web): add customer cancel/return controls and rider proof-of-delivery UI"
```

---

### Task 81: `apps/admin` Persistent Courier Dispatch & Returns/RMA Queue

**Files:**
- Modify: `apps/admin/lib/api/ordersApi.ts`
- Modify: `apps/admin/app/dispatch/page.tsx`
- Modify: `apps/admin/app/orders/page.tsx`
- Create: `apps/admin/__tests__/DispatchPage.test.tsx`

**Step 1: Write the failing tests**
- Verify `dispatch/page.tsx` loads couriers from `/api/v1/orders/admin/couriers/` instead of hardcoded `INITIAL_COURIERS` and calls `/api/v1/orders/admin/dispatch/assign/` on assignment.

**Step 2: Run test to verify it fails**

Run: `pnpm --filter admin test`
Expected: FAIL.

**Step 3: Write minimal implementation**
- Add `fetchAdminCouriers`, `assignCourierDispatch`, `fetchAdminReturns`, `updateAdminReturn` in `ordersApi.ts`; cut over `dispatch/page.tsx` to live APIs and add Returns/RMA tab/actions in `orders/page.tsx`.

**Step 4: Run tests to verify pass**

Run: `pnpm --filter admin test && pnpm --filter admin typecheck && pnpm --filter admin build`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/admin
git commit -m "feat(admin): integrate live courier dispatch API and returns RMA management"
```

---

### Task 82: Full Cross-Stack Verification (Gates 1–4)

**Files:**
- Modify: `scripts/verify_e2e_pipeline.py` (cover Guest Cancel + Return/RMA + POD)
- Update: `docs/plans/task.md`

**Step 1: Verify static checks, migrations, lint & security**
- Run `pnpm turbo run typecheck lint test build --concurrency=1 --force`
- Run `TESTING=True python manage.py makemigrations --check --dry-run` across all 5 microservices
- Run `ruff check --config ruff.toml .` and `gitleaks` entropy checks

**Step 2: Run all Python unit & integration suites**
- Run `python scripts/run_all_tests.py` + `packages/py-common` pytest + `ecommerce-django-backend` pytest

**Step 3: Live Docker Compose + Gateway E2E + Browser Gate 4**
- Rebuild all services (`docker compose ... up -d --build --wait`), seed, run `process_outbox`, run all live verification scripts, and execute Chromium Gate 4 UI E2E across `http://localhost:3000` (guest checkout, cancel, KHQR, tracking, rider POD, password change) & `http://localhost:3001` (live dispatch & RMA approval).

**Step 4: Commit & PR**

```bash
git add scripts docs/plans/task.md
git commit -m "chore(qa): update E2E suite and verify production readiness roadmap"
```
