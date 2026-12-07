# University Final FullStack & DevOps Readiness Implementation Plan

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Goal:** Resolve all P0 demo blockers, distributed saga bugs, security gaps, Antislop UI/copy violations, missing e-commerce workflows, Docker Compose/Kubernetes drift, and CI/CD observability gaps across `ec-monorepo` for University Final defense readiness on both Docker Compose and Kubernetes.

**Architecture:** Execute Approach 1 in 4 ship-ready waves within the existing 5-service Django boundary (`user`, `product`, `order`, `payment`, `notification`), Nginx API Gateway, logical multi-DB PostgreSQL, and Next.js 16 frontends (`apps/web`, `apps/admin`). Every wave leaves both Docker Compose and Kubernetes deployable and adheres strictly to `@test-driven-development`, `@antislop` (during mode: zero em dashes, zero fake stats/reviews, zero dead controls, defined CSS tokens), and `@verification-before-completion`.

**Tech Stack:** Django 6.1+, Django REST Framework 3.15+, PostgreSQL 16, Next.js 16.4, React 19.3, TypeScript 5, Tailwind CSS v4, MapLibre GL, Nginx, Docker Compose, Kubernetes (Kustomize), GitHub Actions, Pytest, Vitest 5, Ruff, Trivy, Turborepo.

**Design Doc:** `docs/plans/2026-12-05-university-final-readiness-design.md`

---

## Wave 1: P0 Demo Blockers, Distributed Saga Safety, Security & Antislop Hard Gate

### Task 93: Enforce JWT `token_type == "access"` Across All Services, Fix `py-common` & Speed Up `user-service` Tests

**Files:**
- Modify: `backend/services/product-service/apps/core/admin_permissions.py:9-24`
- Modify: `backend/services/order-service/apps/core/admin_permissions.py:9-24`
- Modify: `backend/services/notification-service/apps/core/admin_permissions.py:9-24`
- Modify: `backend/services/order-service/apps/cart/views.py:15-28`
- Modify: `backend/services/payment-service/apps/payments/views.py:25-39`
- Modify: `backend/services/user-service/config/settings.py:108-116`
- Modify: `packages/py-common/pyproject.toml:1-15`
- Modify: `packages/py-common/py_common/khqr.py:42-97`
- Test: `backend/services/order-service/tests/test_permissions_and_settings.py`
- Test: `backend/services/payment-service/tests/test_payment_service.py`
- Test: `packages/py-common/tests/test_py_common.py`

**Step 1: Write the failing tests**

Append to `backend/services/order-service/tests/test_permissions_and_settings.py`:

```python
import jwt
from django.conf import settings
from rest_framework.test import APIClient


def test_admin_orders_rejects_refresh_token_as_bearer(db):
    secret = getattr(settings, "JWT_SECRET_KEY", settings.SECRET_KEY)
    refresh_token = jwt.encode(
        {"user_id": 1, "is_staff": True, "token_type": "refresh"},
        secret,
        algorithm="HS256",
    )
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh_token}")
    resp = client.get("/api/v1/orders/admin/")
    assert resp.status_code in (401, 403)
```

Append to `packages/py-common/tests/test_py_common.py`:

```python
def test_khqr_matches_payment_service_tag29_and_tag99():
    from decimal import Decimal
    from py_common.khqr import generate_khqr_payload, generate_khqr_md5

    payload = generate_khqr_payload(
        bakong_account_id="clothes@abaa",
        merchant_name="Clothes Apparel Co",
        merchant_city="Phnom Penh",
        amount=Decimal("25.50"),
        currency="USD",
        bill_number="CLO-20261205-TEST",
        expiration_minutes=15,
        timestamp_ms=1764900000000,
    )
    assert "52045999" in payload
    assert "9934" in payload
    assert len(generate_khqr_md5(payload)) == 32
```

**Step 2: Run tests to verify they fail**

Run:
```powershell
Push-Location backend/services/order-service; pytest tests/test_permissions_and_settings.py -v; Pop-Location
pytest packages/py-common/tests -v
```
Expected: `test_admin_orders_rejects_refresh_token_as_bearer` FAILS (returns `200`), and `packages/py-common/tests` FAILS with `ModuleNotFoundError: No module named 'py_common'`.

**Step 3: Write minimal implementation**

In `decode_bearer_payload()` across `product-service`, `order-service`, and `notification-service` (`apps/core/admin_permissions.py`):

```python
    try:
        payload = jwt.decode(parts[1], secret, algorithms=['HS256'])
    except jwt.ExpiredSignatureError:
        raise AuthenticationFailed("Authentication token has expired.")
    except jwt.PyJWTError as exc:
        raise AuthenticationFailed(f"Invalid authentication token: {exc}")
    if payload.get('token_type') != 'access':
        raise AuthenticationFailed("Invalid token type: expected access token.")
    return payload
```

In `backend/services/order-service/apps/cart/views.py` (`get_current_user_id`) and `backend/services/payment-service/apps/payments/views.py` (`_decode_jwt_payload`):

```python
payload = jwt.decode(token, secret, algorithms=['HS256'])
if payload.get('token_type') != 'access':
    return None
return payload.get('user_id')  # or return payload in payment-service
```

In `backend/services/user-service/config/settings.py` (right after `AUTH_PASSWORD_VALIDATORS`):

```python
if is_test:
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
```

In `packages/py-common/pyproject.toml`, append:

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
```

In `packages/py-common/py_common/khqr.py`, align `generate_khqr_payload` to emit Tag 29 subtag `02`, MCC `5999`, Tag 99 (`timestamp_ms` + `expiration_minutes`), and export `generate_khqr_md5(payload: str) -> str` matching `backend/services/payment-service/apps/payments/khqr.py`.

**Step 4: Run tests to verify they pass**

Run:
```powershell
Push-Location backend/services/order-service; pytest tests/test_permissions_and_settings.py -v; Pop-Location
Push-Location backend/services/user-service; pytest -q; Pop-Location
Push-Location packages/py-common; pytest -v; Pop-Location
```
Expected: ALL PASS (`user-service` completes 19/19 in < 5 seconds).

**Step 5: Commit**

```bash
git add backend/services/*/apps/core/admin_permissions.py backend/services/order-service/apps/cart/views.py backend/services/payment-service/apps/payments/views.py backend/services/user-service/config/settings.py packages/py-common/ backend/services/order-service/tests/test_permissions_and_settings.py
git commit -m "fix(security): enforce access token_type across services, align py-common, and speed up user tests"
```

---

### Task 94: Fix KHQR Refresh vs Stock Reservation Distributed Saga & Bakong Error Handling

**Files:**
- Modify: `backend/services/product-service/apps/inventory/services.py:61-101`
- Modify: `backend/services/product-service/apps/inventory/views.py:156-168`
- Modify: `backend/services/product-service/apps/inventory/urls.py:23-28`
- Modify: `backend/services/order-service/apps/orders/client.py:61-72`
- Modify: `backend/services/order-service/apps/orders/views.py:194-214`
- Modify: `backend/services/order-service/apps/orders/urls.py:36-40`
- Modify: `backend/services/payment-service/apps/payments/client.py:24-53`
- Modify: `backend/services/payment-service/apps/payments/providers.py:58-72`
- Modify: `backend/services/payment-service/apps/payments/views.py:319-376,487-501`
- Test: `backend/services/product-service/tests/test_product_service.py`
- Test: `backend/services/order-service/tests/test_order_service.py`
- Test: `backend/services/payment-service/tests/test_payment_service.py`

**Step 1: Write the failing tests**

1. Add to `backend/services/product-service/tests/test_product_service.py`:

```python
def test_extend_reservation_extends_pending_and_rejects_expired(
    self, internal_headers, variant
):
    create_resp = self.client.post(
        "/internal/inventory/reservations/",
        {"order_id": "CLO-EXT-1", "items": [{"variant_id": variant.id, "quantity": 1}], "ttl_minutes": 5},
        format="json",
        **internal_headers,
    )
    assert create_resp.status_code == 201
    res_id = create_resp.data["id"]
    old_exp = create_resp.data["expires_at"]

    ext_resp = self.client.post(
        f"/internal/inventory/reservations/{res_id}/extend/",
        {"ttl_minutes": 15},
        format="json",
        **internal_headers,
    )
    assert ext_resp.status_code == 200
    assert ext_resp.data["expires_at"] > old_exp
```

2. Add to `backend/services/payment-service/tests/test_payment_service.py`:

```python
def test_khqr_refresh_fails_closed_when_order_reservation_unavailable(monkeypatch, db):
    payment = Payment.objects.create(
        order_id=uuid.uuid4(),
        order_number="CLO-REF-409",
        payment_method="KHQR",
        amount_usd=Decimal("40.00"),
        amount_khr=164000,
        status="EXPIRED",
    )
    monkeypatch.setattr(
        OrderServiceClient,
        "get_order_summary",
        classmethod(lambda cls, oid: {"id": oid, "status": "PENDING", "payment_status": "UNPAID", "guest_access_token": "tok-1"}),
    )
    monkeypatch.setattr(
        OrderServiceClient,
        "extend_order_reservation",
        classmethod(lambda cls, oid, ttl_minutes=15: (False, "STOCK_UNAVAILABLE")),
    )
    client = APIClient()
    resp = client.post(f"/api/v1/payments/{payment.id}/refresh/", HTTP_X_ORDER_TOKEN="tok-1")
    assert resp.status_code == 409


def test_bakong_provider_raises_on_401_unauthorized(monkeypatch):
    class FakeResp:
        status_code = 401
        def json(self):
            return {"responseCode": 1, "responseMessage": "Unauthorized"}

    monkeypatch.setenv("BAKONG_API_TOKEN", "expired-token")
    monkeypatch.setattr("apps.payments.providers.requests.post", lambda *a, **kw: FakeResp())
    with pytest.raises(BakongProviderError):
        BakongOpenAPIProvider.check_transaction_by_md5("abc123")
```

**Step 2: Run tests to verify they fail**

Run:
```powershell
Push-Location backend/services/product-service; pytest tests/test_product_service.py -k extend_reservation -v; Pop-Location
Push-Location backend/services/payment-service; pytest tests/test_payment_service.py -k "reservation_unavailable or 401_unauthorized" -v; Pop-Location
```
Expected: FAIL (`404` on `/extend/`, `200` instead of `409`, and no `BakongProviderError` raised on `401`).

**Step 3: Write minimal implementation**

1. In `product-service/apps/inventory/services.py`, add `ReservationService.extend_reservation(cls, reservation_id, ttl_minutes: int = 15) -> StockReservation`:
   - `select_for_update()` on `StockReservation`.
   - Reject `status != 'PENDING'` or `expires_at <= now` with a `ReservationExpiredError`.
   - Update `reservation.expires_at = timezone.now() + datetime.timedelta(minutes=ttl_minutes)` and save.
   - Expose `ExtendStockReservationView` at `internal/inventory/reservations/<uuid:reservation_id>/extend/` returning `200` on success or `409 RESERVATION_EXPIRED` on expiry.
2. In `order-service`:
   - Add `ProductServiceClient.extend_stock(reservation_id, ttl_minutes=15) -> tuple[bool, int]`.
   - Add `InternalOrderExtendReservationView` at `internal/orders/<uuid:order_id>/extend-reservation/` (`IsInternalService`): rejects `CANCELLED`/`PAID` (`400`), calls `ProductServiceClient.extend_stock()`, and if `409` (expired), attempts `ProductServiceClient.reserve_stock()` using `order.items.all()`, updates `order.stock_reservation_id`, and returns `200`; if out of stock, returns `409 STOCK_UNAVAILABLE`.
3. In `payment-service`:
   - Add `OrderServiceClient.extend_order_reservation(order_id, ttl_minutes=15) -> tuple[bool, str]` calling `/internal/orders/{order_id}/extend-reservation/`.
   - Call `OrderServiceClient.extend_order_reservation()` inside `PaymentRefreshView.post()` BEFORE `_assign_fresh_khqr()`; return `409` if stock unavailable or `503` if order-service unreachable.
   - In `PaymentVerifyView.post()` demo branch (`else:` lines 487-501), check `payment_lookup.status == 'EXPIRED'` or `expires_at <= now` and return `400 PAYMENT_EXPIRED`.
   - In `BakongOpenAPIProvider.check_transaction_by_md5()`, raise `BakongProviderError(f"Bakong API auth/rate error: HTTP {resp.status_code}")` when `resp.status_code in (401, 403, 429)` or `resp.status_code >= 500`.

**Step 4: Run tests to verify they pass**

Run:
```powershell
Push-Location backend/services/product-service; pytest -q; Pop-Location
Push-Location backend/services/order-service; pytest -q; Pop-Location
Push-Location backend/services/payment-service; pytest -q; Pop-Location
```
Expected: ALL PASS across `product-service`, `order-service`, and `payment-service`.

**Step 5: Commit**

```bash
git add backend/services/product-service backend/services/order-service backend/services/payment-service
git commit -m "fix(saga): extend stock reservation on KHQR refresh and harden Bakong HTTP auth errors"
```

---

### Task 95: Fix `Order` <-> `DeliveryShipment` Sync, `Order.payment_method`, Rider Tokenized Detail & Real Admin Analytics

**Files:**
- Modify: `backend/services/order-service/apps/orders/models.py:30-166`
- Create: `backend/services/order-service/apps/orders/migrations/000X_order_payment_method_and_item_thumbnail.py` (via `makemigrations`)
- Modify: `backend/services/order-service/apps/orders/serializers.py:16-65,187-220`
- Modify: `backend/services/order-service/apps/orders/services.py:55-138`
- Modify: `backend/services/order-service/apps/orders/fulfillment.py:153-178`
- Modify: `backend/services/order-service/apps/orders/client.py:99-154`
- Modify: `backend/services/order-service/apps/orders/views.py:130-156,274-290,483-563`
- Modify: `backend/services/product-service/apps/inventory/serializers.py` (include `product_thumbnail` on reservation item response)
- Test: `backend/services/order-service/tests/test_admin_orders.py`
- Test: `backend/services/order-service/apps/orders/tests/test_delivery_api.py`

**Step 1: Write the failing tests**

Add to `backend/services/order-service/tests/test_admin_orders.py`:

```python
def test_admin_status_transition_syncs_delivery_shipment_and_timeline(admin_client, paid_order_with_shipment):
    resp = admin_client.patch(
        f"/api/v1/orders/admin/{paid_order_with_shipment.order_number}/status/",
        {"status": "DELIVERED", "notes": "Delivered by rider"},
        format="json",
    )
    assert resp.status_code == 200
    paid_order_with_shipment.shipment.refresh_from_db()
    assert paid_order_with_shipment.shipment.status == "DELIVERED"
    assert paid_order_with_shipment.shipment.delivered_at is not None
    assert paid_order_with_shipment.shipment.timeline.filter(status="DELIVERED").exists()


def test_admin_dashboard_stats_returns_real_sales_series(admin_client, paid_order_with_shipment):
    resp = admin_client.get("/api/v1/orders/admin/stats/")
    assert resp.status_code == 200
    assert "sales_series" in resp.data
    assert set(resp.data["sales_series"].keys()) == {"7d", "30d", "90d"}
    assert len(resp.data["sales_series"]["7d"]) == 7
```

Add to `backend/services/order-service/apps/orders/tests/test_delivery_api.py`:

```python
def test_tracking_view_returns_recipient_pii_only_with_valid_rider_token(db, shipment):
    client = APIClient()
    anon = client.get(f"/api/v1/orders/tracking/{shipment.tracking_number}/")
    assert anon.status_code == 200
    assert "recipient_phone" not in anon.data

    rider = client.get(
        f"/api/v1/orders/tracking/{shipment.tracking_number}/",
        HTTP_X_RIDER_TOKEN=shipment.rider_token,
    )
    assert rider.status_code == 200
    assert rider.data["recipient_phone"] == shipment.recipient_phone
    assert rider.data["recipient_name"] == shipment.recipient_name
```

**Step 2: Run tests to verify they fail**

Run:
```powershell
Push-Location backend/services/order-service; pytest tests/test_admin_orders.py apps/orders/tests/test_delivery_api.py -v; Pop-Location
```
Expected: FAIL (`shipment.status` stays `PACKED`, `sales_series` missing, `recipient_phone` missing for rider).

**Step 3: Write minimal implementation**

1. Add `payment_method = models.CharField(max_length=20, choices=(('KHQR', 'Bakong KHQR'), ('COD', 'Cash on Delivery'), ('CARD', 'Card')), default='KHQR')` to `Order` and `product_thumbnail = models.CharField(max_length=500, blank=True)` to `OrderItem`; generate migration via `python manage.py makemigrations`.
2. In `CheckoutService.process_checkout()`: store `payment_method=customer_data.get('payment_method', 'KHQR').upper()` and persist `product_thumbnail` on `OrderItem` (from product-service reservation item or fallback item payload).
3. In `CheckoutView.post()` for `COD`: set `order.status = 'CONFIRMED'` before saving so `pending_fulfillment_count` includes newly placed COD orders. In `FulfillmentService.create_shipment_for_order()`, set `occurred_at=now` (no `- timedelta(minutes=5)`).
4. In `AdminOrderStatusUpdateView.patch()`:
   - Sync `order.shipment` when `order.status` transitions: `SHIPPED` -> `OUT_FOR_DELIVERY`, `DELIVERED` -> `DELIVERED` (+ `delivered_at = now`), `CANCELLED` -> `RETURNED`, and append a `DeliveryTimelineEvent`.
   - Pass `payment_method=order.payment_method` (not hardcoded `'KHQR'`) to `NotificationServiceClient.notify_admin_new_order()`.
   - In `order-service/apps/orders/client.py` line 114, replace the em dash (`U+2014`) with `":"`: `subject = f"{headline}: {order.order_number}"`.
5. In `PublicDeliveryTrackingView.get()`: check `X-Rider-Token` (or `?token=`) via `hmac.compare_digest` against `shipment.rider_token` (or `IsAdminOrStaffUser`). Return `DeliveryShipmentSerializer(shipment)` when authorized, else `PublicDeliveryShipmentSerializer(shipment)`.
6. In `AdminDashboardStatsView.get()`: compute real daily/bucketed `sales_series` (`7d`, `30d`, `90d`) using `TruncDate('created_at')` + `Sum('total_usd')` + `Count('id')` over non-cancelled paid/confirmed orders; include `date`, `revenue`, `orders` for every bucket (zero-filled for quiet days).

**Step 4: Run tests and migration check**

Run:
```powershell
$env:TESTING='True'; Push-Location backend/services/order-service; python manage.py makemigrations --check --dry-run; pytest -q; Pop-Location
```
Expected: `No changes detected`, ALL tests PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service backend/services/product-service
git commit -m "feat(order-service): sync shipment lifecycle, persist payment_method/thumbnails, tokenized rider view, and real sales series"
```

---

### Task 96: Fix `apps/web` `forest` Token, Unlock Guest Checkout, Prevent Duplicate KHQR Orders & Harden `KhqrModal`

**Files:**
- Modify: `apps/web/app/globals.css:37-58`
- Modify: `apps/web/app/checkout/page.tsx:86-92,141-299,362-375,770-889`
- Modify: `apps/web/app/login/page.tsx:146-153,324-333`
- Modify: `apps/web/components/KhqrModal.tsx:101-218`
- Test: `apps/web/__tests__/KhqrModal.test.tsx`
- Create: `apps/web/__tests__/checkout-guest.test.tsx`

**Step 1: Write the failing tests**

Append to `apps/web/__tests__/KhqrModal.test.tsx`:

```tsx
it("closes when Escape key is pressed", () => {
  const onClose = vi.fn();
  render(
    <KhqrModal
      isOpen={true}
      onClose={onClose}
      onSuccess={vi.fn()}
      paymentId="pay-esc"
      orderNumber="CLO-ESC-1"
      khqrPayload="000201..."
      amountUsd={25}
      amountKhr={102500}
    />
  );
  fireEvent.keyDown(window, { key: "Escape" });
  expect(onClose).toHaveBeenCalledTimes(1);
});
```

Create `apps/web/__tests__/checkout-guest.test.tsx` verifying that an unauthenticated user (`user = null`, `isAuthLoaded = true`) with cart items renders the Checkout form instead of calling `router.replace("/login?redirect=/checkout")`, and that reopening KHQR for the same cart reuses the active pending payment instead of calling `submitOrderCheckout` twice.

**Step 2: Run tests to verify they fail**

Run: `pnpm --filter web test -- __tests__/KhqrModal.test.tsx __tests__/checkout-guest.test.tsx`
Expected: FAIL (`Escape` does not call `onClose`; unauthenticated checkout redirects to `/login`).

**Step 3: Write minimal implementation**

1. In `apps/web/app/globals.css` inside `@theme inline`: add `--color-forest: var(--sage-forest);` (fixes all 20+ invisible `bg-forest`/`text-forest`/`border-forest` elements immediately).
2. In `apps/web/app/checkout/page.tsx`:
   - Remove Guard 1 (`if (isAuthLoaded && !user) router.replace("/login?redirect=/checkout")`) and remove the blocking `!user` render early-return; display an optional inline "Have an account? Sign in for faster checkout" banner when `!user`.
   - Gate the "Demo Autofill" bar behind `process.env.NEXT_PUBLIC_ALLOW_DEMO_PAYMENT === "true"` and make it fill form fields only (never call `loginWithDemo()` and hijack an authenticated session!).
   - Persist `pendingKhqrRef` / state keyed by cart signature so closing `KhqrModal` and clicking Confirm Order again reopens the existing `KhqrModal` instead of creating a duplicate order/stock reservation.
   - Store `guest_access_token` in `sessionStorage` (`order_token:${orderNumber}`) and pass `?token=${encodeURIComponent(token)}` on redirect to `/invoice/${orderNumber}` when checking out as guest.
   - Remove the duplicate top `serverError` block (lines 365-369), keep only the accessible `role="alert"` block, and remove the em dash (`U+2014`) on line 796 (`Confirm Order ($${calculatedTotal.toFixed(2)} USD)`).
3. In `apps/web/app/login/page.tsx`: fix line 151 label (`redirectUrl.includes("checkout") ? "Checkout" : redirectUrl.includes("profile") ? "Account" : "Catalog"`).
4. In `apps/web/components/KhqrModal.tsx`:
   - Add `useEffect` listening for `Escape` key to call `onClose()`.
   - Replace `"DevClothes"` fallback with `"Clothes Apparel Co"`.
   - Sync `secondsRemaining` whenever `expiresAt` or `isOpen` changes.

**Step 4: Run tests to verify they pass**

Run: `pnpm --filter web test -- __tests__/KhqrModal.test.tsx __tests__/checkout-guest.test.tsx`
Expected: PASS.

**Step 5: Commit**

```bash
git add apps/web/app/globals.css apps/web/app/checkout/page.tsx apps/web/app/login/page.tsx apps/web/components/KhqrModal.tsx apps/web/__tests__/
git commit -m "fix(web): define forest token, unlock guest checkout, prevent duplicate KHQR orders, and add Escape handler"
```

---

### Task 97: Fix `apps/web` Customer Flows, Token Refresh & Antislop Hard Gate Cleanup

**Files:**
- Modify: `apps/web/lib/apiClient.ts:9-24,70-92`
- Modify: `apps/web/context/AuthContext.tsx:8-260`
- Modify: `apps/web/lib/api.ts:460-486,600-626`
- Modify: `apps/web/app/profile/components/OrderHistoryTab.tsx:11-178,340-366`
- Modify: `apps/web/components/InvoiceClient.tsx:135-145,315-325`
- Modify: `apps/web/components/Header.tsx:96-125,610-685`
- Modify: `apps/web/components/Footer.tsx:54-195,305-320`
- Modify: `apps/web/components/NewsletterForm.tsx:1-45`
- Modify: `apps/web/components/AddToCartButton.tsx:135-150`
- Modify: `apps/web/app/page.tsx:148-250,419-502`
- Modify: `apps/web/app/products/[id]/page.tsx:38-70,165-192`
- Test: `apps/web/__tests__/lib-core.test.ts`
- Create: `apps/web/__tests__/order-history-and-invoice.test.tsx`

**Step 1: Write the failing tests**

Create `apps/web/__tests__/order-history-and-invoice.test.tsx`:
- Asserts `OrderHistoryTab` renders the `"No orders yet"` empty state (NEVER fake `"Sophea Chan"` demo orders) when `fetchCustomerOrders()` returns `[]`.
- Asserts `SHIPPED` renders `"Out for Delivery"` / `"Shipped"` and `CANCELLED` renders `"Cancelled"` (NEVER `"Pending"`).
- Asserts `InvoiceClient` renders `"Awaiting Payment"` (NEVER `"Paid"`) when `paymentStatus === "UNPAID"` and `paymentMethod === "khqr"`.

Update `apps/web/__tests__/lib-core.test.ts`:
- Asserts `getApiBase()` defaults to `http://127.0.0.1/api/v1` (Port 80, matching Docker Gateway and `adminApiClient.ts`).
- Asserts `apiClient` attempts silent JWT refresh via `POST /auth/refresh/` on `401` when `clothes_refresh_token` is present before firing `clothes:auth-expired`.

**Step 2: Run tests to verify they fail**

Run: `pnpm --filter web test -- __tests__/order-history-and-invoice.test.tsx __tests__/lib-core.test.ts`
Expected: FAIL (demo orders injected, `CANCELLED` shows `Pending`, `InvoiceClient` shows `Paid`, default port is `:8000`).

**Step 3: Write minimal implementation**

1. `apps/web/lib/apiClient.ts` & `AuthContext.tsx`:
   - Change default fallback URL from `http://127.0.0.1:8000/api/v1` to `http://127.0.0.1/api/v1`.
   - Store `tokens.refresh` in `clothes_refresh_token`; on `401`, retry once after calling `POST /auth/refresh/` (with single-flight lock); clear both tokens only if refresh fails.
   - Remove offline fake `mock-google-jwt-*` fallback and silent tokenless `loginWithDemo` fallback.
2. `apps/web/lib/api.ts`: map `item.product_thumbnail || "/collection/ctrl-blazer.webp"` and `data.payment_method?.toLowerCase()` on `fetchOrderDetail` and `fetchCustomerOrders`.
3. `OrderHistoryTab.tsx`: delete `DEMO_ORDERS` injection; add explicit `shipped`, `cancelled`, `refunded` status badge branches; show a **"Resume KHQR Payment"** button for `UNPAID` + `KHQR` + non-cancelled orders opening `KhqrModal`.
4. `InvoiceClient.tsx`: render true payment status (`PAID` -> `"Paid"`, `REFUNDED` -> `"Refunded"`, `status === "cancelled"` -> `"Cancelled"`, `COD` -> `"Due at Delivery"`, else `"Awaiting Payment"`).
5. **Antislop Hard Gate Cleanup (`R-02, R-17, R-18, R-24, R-26, R-32, R-36, R-38`):**
   - `apps/web/app/page.tsx`: compute real department counts dynamically from `allProducts`; remove fictional customer testimonials (`Sophea C.`, `Vireak R.`, `Dara K.`) and replace with factual Cambodia Delivery & Exchange Service Guarantees section; bind Telegram CTA to `process.env.NEXT_PUBLIC_TELEGRAM_URL || "https://t.me/clothesconcierge"`.
   - `Footer.tsx` & `NewsletterForm.tsx`: fix `/catalog?dept=shoes`, `/#pieces`, logged-in account link `/profile`; remove nonexistent `WELCOME10` discount code promise (confirm capsule alert signup honestly without promising an unsupported checkout coupon); remove em dash on line 314.
   - `Header.tsx`: use Next.js `useRouter().push()` instead of `window.location.href`; fix denim mega-menu filter (`search: "Denim"` instead of `subcategory: "sweater"`); fix Lookbook button off-homepage (`router.push("/#pieces")`).
   - `AddToCartButton.tsx`: replace dead `"Fit & Size Guide"` `<span>` with a real `<button type="button">` opening an accessible Size Chart modal (closable with `Escape`).
   - `apps/web/app/products/[id]/page.tsx` & `catalog/page.tsx`: replace `"Authentic NBC Bakong Partner"` with `"Bakong KHQR & COD Supported"`, replace `"Taxes calculated at checkout"` with `"VAT included in listed price"`, and replace em dashes in metadata titles/alt text with `":"` or `"-"`.

**Step 4: Run tests and lint**

Run: `pnpm --filter web test && pnpm --filter web typecheck && pnpm --filter web lint`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add apps/web/
git commit -m "fix(web): real order history, honest invoice status, JWT refresh, and antislop hard-gate cleanup"
```

---

### Task 98: Fix `apps/admin` Orders Filter, Inventory Pagination/Search, Real Analytics Chart & Antislop Hard Gate

**Files:**
- Modify: `backend/services/product-service/apps/inventory/views.py:169-196`
- Modify: `apps/admin/app/orders/page.tsx:104-126,188-201`
- Modify: `apps/admin/app/orders/[orderNumber]/page.tsx:249-260`
- Modify: `apps/admin/app/inventory/page.tsx:16-55`
- Modify: `apps/admin/components/dashboard/SalesTrajectoryChart.tsx:1-220`
- Modify: `apps/admin/app/page.tsx:238-281`
- Modify: `apps/admin/components/AdminHeader.tsx:117-162`
- Modify: `apps/admin/app/login/page.tsx:12-16,120-126`
- Test: `backend/services/product-service/tests/test_admin_inventory.py`
- Create: `apps/admin/__tests__/AdminOperations.test.tsx`

**Step 1: Write the failing tests**

1. Add to `backend/services/product-service/tests/test_admin_inventory.py`:

```python
def test_admin_inventory_respects_limit_and_offset(admin_client, seeded_variants):
    resp = admin_client.get("/api/v1/inventory/admin/?limit=2&offset=1")
    assert resp.status_code == 200
    assert resp.data["count"] >= 3
    assert len(resp.data["results"]) == 2
```

2. Create `apps/admin/__tests__/AdminOperations.test.tsx`:
   - Asserts `SalesTrajectoryChart` renders real `series` prop totals (and shows an honest empty state when all values are `0`, NEVER `$246,000` hardcoded numbers).
   - Asserts `AdminOrdersQueuePage` payment dropdown offers `ALL`, `UNPAID`, `PAID`, `REFUNDED` (no `PENDING`/`FAILED`).
   - Asserts `AdminHeader` search submits to `/orders?search=<query>` on Enter and displays emerald styling when online.

**Step 2: Run tests to verify they fail**

Run:
```powershell
Push-Location backend/services/product-service; pytest tests/test_admin_inventory.py -k limit_and_offset -v; Pop-Location
pnpm --filter admin test -- __tests__/AdminOperations.test.tsx
```
Expected: FAIL.

**Step 3: Write minimal implementation**

1. `product-service/apps/inventory/views.py` (`AdminInventoryListView.get()`): parse integer `limit` (default `50`, max `200`, >= 1) and `offset` (default `0`, >= 0) with `400 INVALID_PAGINATION` validation, returning `{"count": total_count, "results": serializer.data}` over `qs[offset:offset + limit]`.
2. `apps/admin/app/inventory/page.tsx`: wrap with `<Suspense>` and initialize `search` from `useSearchParams().get("search") || ""` so dashboard Restock links pre-filter the SKU immediately.
3. `apps/admin/app/orders/page.tsx`: update `paymentFilter` `<option>` values to `ALL`, `UNPAID`, `PAID`, `REFUNDED`, and support `useSearchParams().get("search")` for global header search deep-links; update `getPaymentBadge` for `UNPAID`, `PAID`, `REFUNDED`.
4. `apps/admin/app/orders/[orderNumber]/page.tsx`: gate `"Mark Payment Paid"` behind `paymentStatus !== "PAID" && currentStatus !== "CANCELLED"`.
5. `apps/admin/components/dashboard/SalesTrajectoryChart.tsx` & `apps/admin/app/page.tsx`:
   - Pass `salesSeries={stats?.sales_series}` from `AdminOverviewPage` into `SalesTrajectoryChart`.
   - Delete hardcoded `DATA_7D`, `DATA_30D`, `DATA_90D`; plot real `salesSeries[range]` revenue and orders with a clean empty state when no sales exist yet.
   - Remove hardcoded `trendPercent={5.8}` and `subtext="Target reached: 92.4% of goal"` from `StatCard` in `apps/admin/app/page.tsx`; show real paid order count subtext instead.
6. `apps/admin/components/AdminHeader.tsx`:
   - Wrap the `⌘K` search input in a `<form>` that navigates to `/inventory?search=...` when query starts with `SKU`/`CLO-` variant pattern or `/orders?search=...` otherwise (plus clear button).
   - Style the connected gateway pill emerald (`bg-emerald-50 border-emerald-200 text-emerald-800`) and compute the displayed host/port dynamically from `getApiBase()` (no hardcoded `"Port 80"`).
7. `apps/admin/app/login/page.tsx`: gate initial demo email/password pre-fill behind `process.env.NODE_ENV !== "production"` (empty strings in production builds) and replace `"Clothes EC Monorepo • Design Tokens Normalized"` with `"Clothes EC Store Operations Portal"`.

**Step 4: Run tests and lint**

Run:
```powershell
Push-Location backend/services/product-service; pytest -q; Pop-Location
pnpm --filter admin test && pnpm --filter admin typecheck && pnpm --filter admin lint
```
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add backend/services/product-service apps/admin/
git commit -m "fix(admin): align payment filters, paginate inventory, wire live sales chart and header search"
```

---

### Task 99: Fix Rider Portal Runtime Crash & Add Token-Authorized Delivery Completion + POD

**Files:**
- Modify: `backend/services/order-service/apps/orders/models.py:184-241`
- Create: `backend/services/order-service/apps/orders/migrations/000X_shipment_pod_fields.py`
- Modify: `backend/services/order-service/apps/orders/serializers.py:101-186`
- Modify: `backend/services/order-service/apps/orders/views.py:320-377`
- Modify: `backend/services/order-service/apps/orders/urls.py:31-35`
- Modify: `apps/web/lib/api.ts:489-570`
- Modify: `apps/web/app/rider/[trackingNumber]/page.tsx:1-293`
- Test: `backend/services/order-service/apps/orders/tests/test_delivery_api.py`
- Create: `apps/web/__tests__/RiderTrackingPage.test.tsx`

**Step 1: Write the failing tests**

1. Add to `backend/services/order-service/apps/orders/tests/test_delivery_api.py`:

```python
def test_rider_status_endpoint_requires_pod_otp_or_photo_for_delivered(db, shipment):
    client = APIClient()
    # Missing OTP/photo must fail closed
    bad = client.patch(
        f"/api/v1/orders/tracking/{shipment.tracking_number}/status/",
        {"status": "DELIVERED"},
        format="json",
        HTTP_X_RIDER_TOKEN=shipment.rider_token,
    )
    assert bad.status_code == 400

    # Valid OTP succeeds and syncs Order + Shipment
    ok = client.patch(
        f"/api/v1/orders/tracking/{shipment.tracking_number}/status/",
        {"status": "DELIVERED", "delivery_otp": shipment.delivery_otp},
        format="json",
        HTTP_X_RIDER_TOKEN=shipment.rider_token,
    )
    assert ok.status_code == 200
    shipment.refresh_from_db()
    assert shipment.status == "DELIVERED"
    assert shipment.order.status == "DELIVERED"
```

2. Create `apps/web/__tests__/RiderTrackingPage.test.tsx` verifying that `RiderTrackingPage` passes `token` from query string to `fetchDeliveryTracking(trackingNumber, riderToken)`, does NOT crash if `recipientPhone` is absent, and submits OTP to `updateRiderStatus`.

**Step 2: Run tests to verify they fail**

Run:
```powershell
Push-Location backend/services/order-service; pytest apps/orders/tests/test_delivery_api.py -k pod_otp -v; Pop-Location
pnpm --filter web test -- __tests__/RiderTrackingPage.test.tsx
```
Expected: FAIL (`404` on `/status/`; `TypeError` on missing `recipientPhone`).

**Step 3: Write minimal implementation**

1. Add `delivery_otp = models.CharField(max_length=10, blank=True)`, `proof_photo_url = models.CharField(max_length=500, blank=True)`, and `failure_reason = models.CharField(max_length=255, blank=True)` to `DeliveryShipment` (auto-generate 6-digit numeric `delivery_otp` in `save()` if blank); run `makemigrations`. Expose `delivery_otp` on `OrderDetailDeliveryView` (customer owner sees their handoff OTP) and `AdminDeliveryShipmentSerializer`, NEVER on unauthenticated `PublicDeliveryShipmentSerializer`.
2. Add `RiderStatusUpdateView` at `api/v1/orders/tracking/<str:tracking_number>/status/` authorized identically to `RiderLocationUpdateView` (`X-Rider-Token` via `hmac.compare_digest` or `IsAdminOrStaffUser`):
   - Accepts `status` in `('PICKED_UP', 'OUT_FOR_DELIVERY', 'DELIVERED', 'FAILED_ATTEMPT')`.
   - For `DELIVERED`: requires `hmac.compare_digest(delivery_otp, shipment.delivery_otp)` OR valid `proof_photo_url`; stamps `shipment.delivered_at = now`, sets `order.status = 'DELIVERED'`, appends `DeliveryTimelineEvent`.
   - For `FAILED_ATTEMPT`: requires non-empty `failure_reason` and appends `DeliveryTimelineEvent`.
3. Update `apps/web/lib/api.ts`: accept optional `riderToken?: string` in `fetchDeliveryTracking` (forwarding `X-Rider-Token`) and add `updateRiderStatus(trackingNumber, payload, riderToken)`.
4. Update `apps/web/app/rider/[trackingNumber]/page.tsx`: pass query `token` to `fetchDeliveryTracking`, guard `shipment.recipientPhone` before `.replace()`, style call button with `bg-sage text-paper hover:opacity-90`, and render **"Complete Delivery (OTP / Photo URL)"** and **"Report Failed Attempt"** actions with clear error/success alerts.

**Step 4: Run tests**

Run:
```powershell
Push-Location backend/services/order-service; pytest -q; Pop-Location
pnpm --filter web test -- __tests__/RiderTrackingPage.test.tsx
```
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service apps/web/
git commit -m "fix(rider): prevent recipientPhone crash and add token-authorized delivery POD completion"
```

---

## Wave 2: Missing Core E-Commerce Workflows

### Task 100: `user-service` Real Change Password & Forgot/Reset Password Token Flow

**Files:**
- Modify: `backend/services/user-service/apps/accounts/models.py:1-43`
- Create: `backend/services/user-service/apps/accounts/migrations/000X_password_reset_token.py`
- Modify: `backend/services/user-service/apps/accounts/serializers.py`
- Modify: `backend/services/user-service/apps/accounts/views.py`
- Modify: `backend/services/user-service/apps/accounts/urls.py`
- Modify: `backend/services/user-service/config/settings.py` (add `NOTIFICATION_SERVICE_URL`, `INTERNAL_SERVICE_KEY`, `FRONTEND_SITE_URL`)
- Test: `backend/services/user-service/tests/test_user_service.py`

**Step 1: Write the failing tests**

Add to `backend/services/user-service/tests/test_user_service.py`:
- `test_change_password_requires_correct_current_password_and_updates_hash`
- `test_password_reset_request_returns_generic_200_for_unknown_email`
- `test_password_reset_confirm_consumes_token_once_and_rejects_reuse`

**Step 2: Run tests to verify they fail**

Run: `Push-Location backend/services/user-service; pytest -k "change_password or password_reset" -v; Pop-Location`
Expected: FAIL (`404 Not Found`).

**Step 3: Write minimal implementation**

1. Add `PasswordResetToken` model (`id` UUID, `user` FK, `token_hash` CharField(64, db_index=True), `expires_at` DateTimeField, `used_at` DateTimeField null=True, `created_at`); run `makemigrations`.
2. Add `ChangePasswordView` (`POST /api/v1/auth/password/change/`, `IsAuthenticated`): verifies `user.check_password(current_password)`, enforces `len(new_password) >= 8`, saves `user.set_password(new_password)`.
3. Add `PasswordResetRequestView` (`POST /api/v1/auth/password/reset-request/`, `AllowAny`): looks up active user by email; if found, creates 15-min token storing `hashlib.sha256(raw_token.encode()).hexdigest()`, posts email dispatch to `NOTIFICATION_SERVICE_URL/internal/notifications/` (non-blocking warning on failure); ALWAYS returns `200 {"message": "If an account exists for that email, a reset link has been sent."}`.
4. Add `PasswordResetConfirmView` (`POST /api/v1/auth/password/reset-confirm/`, `AllowAny`): atomically (`select_for_update()`) locates unexpired, unused `token_hash`, validates password >= 8 chars, updates `user.set_password()`, stamps `used_at = timezone.now()`, returns `200`.

**Step 4: Run tests and migration check**

Run: `$env:TESTING='True'; Push-Location backend/services/user-service; python manage.py makemigrations --check --dry-run; pytest -q; Pop-Location`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add backend/services/user-service
git commit -m "feat(user-service): add change password and single-use password reset token endpoints"
```

---

### Task 101: `payment-service` Internal Refund API & `order-service` Refund Client

**Files:**
- Modify: `backend/services/payment-service/apps/payments/models.py:35-45`
- Create: `backend/services/payment-service/apps/payments/migrations/000X_payment_refund_fields.py`
- Modify: `backend/services/payment-service/apps/payments/serializers.py`
- Modify: `backend/services/payment-service/apps/payments/views.py`
- Modify: `backend/services/payment-service/apps/payments/urls.py`
- Modify: `backend/services/order-service/apps/orders/client.py`
- Test: `backend/services/payment-service/tests/test_payment_service.py`

**Step 1: Write the failing tests**

Add to `backend/services/payment-service/tests/test_payment_service.py`:
- `test_internal_refund_transitions_completed_payment_to_refunded_idempotently`
- `test_internal_refund_rejects_pending_or_unpaid_payment`
- `test_internal_refund_requires_internal_service_key`

**Step 2: Run tests to verify they fail**

Run: `Push-Location backend/services/payment-service; pytest -k internal_refund -v; Pop-Location`
Expected: FAIL (`404 Not Found`).

**Step 3: Write minimal implementation**

1. Add `refunded_amount_usd = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))`, `refund_reference = models.CharField(max_length=120, blank=True)`, and `refunded_at = models.DateTimeField(null=True, blank=True)` to `Payment`; run `makemigrations`.
2. Add `InternalOrderPaymentRefundView` (`POST /internal/payments/order/<uuid:order_id>/refund/`, `IsInternalService`):
   - Locks payment with `select_for_update()`.
   - If already `REFUNDED`, returns `200` idempotently.
   - If `status != 'COMPLETED'`, returns `400 PAYMENT_NOT_REFUNDABLE`.
   - Sets `status='REFUNDED'`, `refunded_amount_usd=payment.amount_usd`, `refund_reference=reason_ref`, `refunded_at=now`, creates `PaymentTransaction(action='REFUND_COMPLETED')`, returns `200`.
3. In `order-service/apps/orders/client.py`, add `PaymentServiceClient.refund_order(order_id, reason='') -> bool`.

**Step 4: Run tests and migration check**

Run: `$env:TESTING='True'; Push-Location backend/services/payment-service; python manage.py makemigrations --check --dry-run; pytest -q; Pop-Location`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add backend/services/payment-service backend/services/order-service/apps/orders/client.py
git commit -m "feat(payment-service): add idempotent internal refund endpoint and order-service client"
```

---

### Task 102: `order-service` Customer Self-Cancel & Returns/RMA Workflow

**Files:**
- Modify: `backend/services/order-service/apps/orders/models.py`
- Create: `backend/services/order-service/apps/orders/migrations/000X_return_request.py`
- Modify: `backend/services/order-service/apps/orders/serializers.py`
- Modify: `backend/services/order-service/apps/orders/views.py`
- Modify: `backend/services/order-service/apps/orders/urls.py`
- Test: `backend/services/order-service/tests/test_order_service.py`
- Test: `backend/services/order-service/tests/test_admin_orders.py`

**Step 1: Write the failing tests**

Add to `backend/services/order-service/tests/test_order_service.py`:
- `test_customer_self_cancel_pending_order_releases_stock_and_cancels_shipment`
- `test_customer_self_cancel_blocked_after_shipped`
- `test_customer_return_request_allowed_only_for_delivered_orders`

Add to `backend/services/order-service/tests/test_admin_orders.py`:
- `test_admin_rma_refund_restocks_inventory_and_triggers_payment_refund`

**Step 2: Run tests to verify they fail**

Run: `Push-Location backend/services/order-service; pytest -k "self_cancel or return_request or rma_refund" -v; Pop-Location`
Expected: FAIL (`404 Not Found`).

**Step 3: Write minimal implementation**

1. Add `ReturnRequest` model (`id` UUID, `order` FK `related_name='returns'`, `reason` TextField, `status` in `REQUESTED`/`APPROVED`/`RECEIVED`/`REFUNDED`/`REJECTED`, `refund_amount_usd` DecimalField, `admin_notes` TextField, `restocked_at`, `refunded_at`); run `makemigrations`.
2. Add `CustomerOrderCancelView` (`POST /api/v1/orders/<str:order_number>/cancel/`): authorizes via `_is_order_authorized(request, order)`; allows only `PENDING`/`CONFIRMED`/`PROCESSING` (returns `400` otherwise); atomically marks `order.status = 'CANCELLED'`, sets `shipment.status = 'RETURNED'` if present, calls `ProductServiceClient.release_stock(..., allow_restock_confirmed=True)`, calls `PaymentServiceClient.refund_order()` if `payment_status == 'PAID'` (setting `payment_status = 'REFUNDED'`), records `OrderStatusHistory`, and returns `200`.
3. Add `CustomerReturnRequestView` (`POST /api/v1/orders/<str:order_number>/returns/`): authorizes via `_is_order_authorized`; requires `order.status == 'DELIVERED'` and no open `ReturnRequest`; creates `ReturnRequest(status='REQUESTED', refund_amount_usd=order.total_usd)` (`201`).
4. Add `AdminReturnListView` (`GET /api/v1/orders/admin/returns/`) & `AdminReturnDetailView` (`PATCH /api/v1/orders/admin/returns/<uuid:return_id>/`, `IsAdminOrStaffUser`): on transition to `REFUNDED`, idempotently restocks confirmed reservation, invokes `PaymentServiceClient.refund_order()`, updates `order.payment_status = 'REFUNDED'`, stamps `restocked_at`/`refunded_at`.

**Step 4: Run tests and migration check**

Run: `$env:TESTING='True'; Push-Location backend/services/order-service; python manage.py makemigrations --check --dry-run; pytest -q; Pop-Location`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service
git commit -m "feat(order-service): add customer self-cancel and returns RMA refund workflow"
```

---

### Task 103: `order-service` Persistent `Courier` Model, Dispatch Assignment & Transactional `OrderOutboxEvent`

**Files:**
- Modify: `backend/services/order-service/apps/orders/models.py`
- Create: `backend/services/order-service/apps/orders/migrations/000X_courier_and_outbox.py`
- Create: `backend/services/order-service/apps/orders/management/commands/process_outbox.py`
- Create: `backend/services/order-service/apps/orders/management/commands/seed_couriers.py`
- Modify: `backend/services/order-service/apps/orders/serializers.py`
- Modify: `backend/services/order-service/apps/orders/views.py`
- Modify: `backend/services/order-service/apps/orders/urls.py`
- Test: `backend/services/order-service/tests/test_admin_orders.py`
- Create: `backend/services/order-service/tests/test_outbox_and_couriers.py`

**Step 1: Write the failing tests**

Create `backend/services/order-service/tests/test_outbox_and_couriers.py`:
- `test_admin_couriers_list_and_dispatch_assign_persists_shipment_driver`
- `test_process_outbox_delivers_pending_events_and_retries_failures_with_backoff`

**Step 2: Run tests to verify they fail**

Run: `Push-Location backend/services/order-service; pytest tests/test_outbox_and_couriers.py -v; Pop-Location`
Expected: FAIL (`ImportError` / `404`).

**Step 3: Write minimal implementation**

1. Add `Courier` model (`courier_code` unique, `name`, `phone`, `vehicle_type` in `SCOOTER`/`VAN`, `plate_number`, `current_lat`, `current_lng`, `battery_percent`, `is_active`) and nullable `courier = models.ForeignKey(Courier, null=True, blank=True, on_delete=models.SET_NULL, related_name='shipments')` on `DeliveryShipment`.
2. Add `OrderOutboxEvent` model (`id` UUID, `aggregate_type`, `aggregate_id`, `event_type`, `payload` JSONField, `status` in `PENDING`/`SENT`/`FAILED`, `attempts`, `next_retry_at`, `last_error`); run `makemigrations`.
3. Add `AdminCourierListCreateView` (`GET/POST /api/v1/orders/admin/couriers/`) and `AdminDispatchAssignView` (`POST /api/v1/orders/admin/dispatch/assign/`): persists `shipment.courier`, copies driver name/phone/vehicle, transitions order to `SHIPPED` and shipment to `OUT_FOR_DELIVERY`, logs `DeliveryTimelineEvent`, and enqueues `ORDER_SHIPPED` outbox event.
4. Enqueue `OrderOutboxEvent` records inside checkout, payment settlement, cancellation, delivery, and refund transactions; implement `python manage.py process_outbox` dispatching pending/due events to `notification-service` with idempotency keys and exponential backoff (`2^attempts` minutes, max 5 attempts -> `FAILED`).
5. Add idempotent `seed_couriers.py` management command seeding 5 realistic Phnom Penh couriers (`CR-082`, `CR-104`, `CR-219`, `CR-305`, `CR-412`).

**Step 4: Run tests and migration check**

Run: `$env:TESTING='True'; Push-Location backend/services/order-service; python manage.py makemigrations --check --dry-run; pytest -q; Pop-Location`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add backend/services/order-service
git commit -m "feat(order-service): add persistent Courier dispatch APIs and transactional OrderOutboxEvent worker"
```

---

### Task 104: `apps/web` Real Account Security, Self-Cancel/Returns UI & Backend Cart API Sync

**Files:**
- Modify: `apps/web/lib/api.ts` (add `changePassword`, `requestPasswordReset`, `confirmPasswordReset`, `cancelCustomerOrder`, `requestOrderReturn`, `fetchServerCart`, `syncServerCartItem`, `removeServerCartItem`)
- Modify: `apps/web/app/profile/components/SecurityTab.tsx:20-55`
- Create: `apps/web/app/forgot-password/page.tsx`
- Create: `apps/web/app/forgot-password/layout.tsx` (`NO_INDEX_METADATA`)
- Create: `apps/web/app/reset-password/page.tsx`
- Create: `apps/web/app/reset-password/layout.tsx` (`NO_INDEX_METADATA`)
- Modify: `apps/web/app/login/page.tsx` (add `"Forgot password?"` link)
- Modify: `apps/web/app/profile/components/OrderHistoryTab.tsx` (add Cancel Order & Request Return modals with Escape support)
- Modify: `apps/web/context/CartContext.tsx` (sync authenticated cart with `/api/v1/cart/` while preserving optimistic UI)
- Create: `apps/web/__tests__/account-and-post-purchase.test.tsx`

**Step 1: Write the failing tests**

Create `apps/web/__tests__/account-and-post-purchase.test.tsx`:
- Asserts `SecurityTab` calls `changePassword()` API and surfaces real server errors (no fake `setTimeout` success).
- Asserts `OrderHistoryTab` renders **Cancel Order** for `PENDING`/`CONFIRMED` orders and **Request Return** for `DELIVERED` orders, calling real APIs.
- Asserts `CartContext` calls `POST /cart/items/` when an auth token is present.

**Step 2: Run tests to verify they fail**

Run: `pnpm --filter web test -- __tests__/account-and-post-purchase.test.tsx`
Expected: FAIL.

**Step 3: Write minimal implementation**

1. Add API contract functions in `apps/web/lib/api.ts`.
2. Replace `setTimeout` mock in `SecurityTab.tsx` with `await changePassword({ current_password, new_password })`.
3. Create `/forgot-password` and `/reset-password` pages matching the Warm Earth Minimalist Editorial design system (no em dashes, accessible labels, error/loading/success states) and link from `/login`.
4. Add Cancel Order confirmation modal and Request Return reason modal (both closable with `Escape`) in `OrderHistoryTab.tsx`.
5. Wire `CartContext.tsx` to hydrate from `GET /cart/` on authenticated login (merging local items cleanly) and mirror `addItem`/`updateQty`/`removeItem` mutations to `/cart/items/` in background without blocking interaction.

**Step 4: Run tests and checks**

Run: `pnpm --filter web test && pnpm --filter web typecheck && pnpm --filter web lint`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add apps/web/
git commit -m "feat(web): wire real password recovery, self-cancel/RMA modals, and backend cart sync"
```

---

### Task 105: `apps/admin` Persistent Courier Dispatch Cutover & Returns/RMA Queue

**Files:**
- Modify: `packages/types/src/index.ts` (add `AdminCourier`, `AdminReturnRequest`, `SalesSeriesPoint`)
- Modify: `apps/admin/lib/api/ordersApi.ts` (add `fetchAdminCouriers`, `assignOrderToCourier`, `fetchAdminReturns`, `updateAdminReturn`)
- Modify: `apps/admin/app/dispatch/page.tsx:1-350`
- Create: `apps/admin/app/returns/page.tsx`
- Modify: `apps/admin/components/AdminSidebar.tsx` (add Returns / RMA nav item)
- Create: `apps/admin/__tests__/DispatchAndReturns.test.tsx`

**Step 1: Write the failing tests**

Create `apps/admin/__tests__/DispatchAndReturns.test.tsx`:
- Asserts `DispatchPage` loads live couriers from `fetchAdminCouriers()` (ZERO hardcoded `ORD-9821`/`ORD-9818` mock data) and loads dispatchable orders across `PENDING`, `CONFIRMED`, and `PROCESSING`.
- Asserts `AdminReturnsPage` renders real RMA requests and triggers `updateAdminReturn(id, { status: "REFUNDED" })`.

**Step 2: Run tests to verify they fail**

Run: `pnpm --filter admin test -- __tests__/DispatchAndReturns.test.tsx`
Expected: FAIL.

**Step 3: Write minimal implementation**

1. Add shared TypeScript interfaces to `packages/types/src/index.ts`.
2. Add courier and returns API wrappers to `apps/admin/lib/api/ordersApi.ts`.
3. Refactor `apps/admin/app/dispatch/page.tsx`:
   - Delete `INITIAL_COURIERS` and random coordinate jitter timer.
   - Fetch real couriers from `/api/v1/orders/admin/couriers/` (with 15s polling when tab visible) and fetch pending dispatch orders across `CONFIRMED` + `PROCESSING` + `PENDING` (`COD`).
   - Wire `handleAssignOrder` to `POST /api/v1/orders/admin/dispatch/assign/` using real customer name and destination address, refreshing from DB afterwards.
4. Create `apps/admin/app/returns/page.tsx` with Approve, Mark Received, Issue Refund & Restock, and Reject actions, plus empty/loading/error states, and link it in `AdminSidebar.tsx`.

**Step 4: Run tests and checks**

Run: `pnpm --filter admin test && pnpm --filter admin typecheck && pnpm --filter admin lint`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add packages/types apps/admin/
git commit -m "feat(admin): replace mock fleet with persistent courier dispatch and add Returns RMA queue"
```

---

## Wave 3: Docker Compose + Kubernetes Parity, Hardening & One-Command Bootstrap

### Task 106: Sync Kubernetes Gateway CORS, ConfigMaps, Externalized Secrets & Outbox CronJob

**Files:**
- Modify: `infrastructure/kubernetes/base/configmaps/gateway-nginx-configmap.yaml:95-100`
- Modify: `infrastructure/kubernetes/base/configmaps/services-config.yaml:8-24`
- Create: `infrastructure/kubernetes/base/secrets/services-secrets.example.yaml`
- Modify: `infrastructure/kubernetes/base/secrets/services-secrets.yaml` (replace plaintext production placeholders or move local dev secret generation into `overlays/local` + `k8s-deploy`)
- Modify: `infrastructure/kubernetes/base/deployments/payment-service.yaml:60-90`
- Modify: `infrastructure/kubernetes/base/deployments/notification-service.yaml:60-90`
- Modify: `infrastructure/kubernetes/base/deployments/user-service.yaml:60-100`
- Modify: `infrastructure/kubernetes/base/deployments/web.yaml:31-40`
- Create: `infrastructure/kubernetes/base/cronjobs/process-order-outbox.yaml`
- Modify: `infrastructure/kubernetes/base/kustomization.yaml:6-31`
- Modify: `infrastructure/kubernetes/overlays/local/patches/services-config-demo.yaml`
- Modify: `scripts/k8s-build-images.ps1` & `scripts/k8s-build-images.sh`
- Modify: `scripts/k8s-deploy.ps1` & `scripts/k8s-deploy.sh`

**Step 1: Write the failing manifest verification check**

Run:
```powershell
kubectl kustomize infrastructure/kubernetes/overlays/local | Select-String -Pattern "Access-Control-Allow-Origin|BAKONG_API_URL|process-order-outbox|BAKONG_API_TOKEN|TELEGRAM_BOT_TOKEN"
```
Expected: FAIL (0 matches across rendered Kustomize output).

**Step 2: Implement Kubernetes parity manifests & scripts**

1. In `infrastructure/kubernetes/base/configmaps/gateway-nginx-configmap.yaml`, align `/api/v1/health` with `backend/api-gateway/nginx.conf`:

```nginx
            location ~ ^/(api/v1/)?health/?$ {
                add_header X-Frame-Options "DENY" always;
                add_header X-Content-Type-Options "nosniff" always;
                add_header X-XSS-Protection "1; mode=block" always;
                add_header Referrer-Policy "strict-origin-when-cross-origin" always;
                add_header Access-Control-Allow-Origin "*" always;
                add_header Access-Control-Allow-Methods "GET, OPTIONS" always;
                add_header Access-Control-Allow-Headers "Content-Type, Authorization" always;
                if ($request_method = OPTIONS) {
                    return 204;
                }
                default_type application/json;
                return 200 '{"gateway": "nginx", "status": "healthy", "runtime": "kubernetes"}';
            }
```

2. In `infrastructure/kubernetes/base/configmaps/services-config.yaml`, add:
   - `BAKONG_API_URL: "https://api-bakong.nbc.gov.kh/v1/"`
   - `KHQR_EXPIRATION_MINUTES: "15"`
   - `BAKONG_POLL_COOLDOWN_SECONDS: "3"`
   - `SMTP_HOST: "smtp.gmail.com"`
   - `SMTP_PORT: "587"`
   - `FRONTEND_SITE_URL: "http://localhost:30000"`
3. Bind optional runtime secret `integration-secrets` (`optional: true`) to:
   - `payment-service.yaml`: `BAKONG_API_TOKEN`
   - `notification-service.yaml`: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `SMTP_USER`, `SMTP_PASSWORD`
4. Create `infrastructure/kubernetes/base/cronjobs/process-order-outbox.yaml` (`schedule: "*/1 * * * *"`, `command: ["python", "manage.py", "process_outbox"]`) and register it in `infrastructure/kubernetes/base/kustomization.yaml`.
5. Add `infrastructure/kubernetes/base/secrets/services-secrets.example.yaml` (documented template for production vault/SealedSecret) and update `scripts/k8s-deploy.{ps1,sh}` to sync `integration-secrets` (`BAKONG_API_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `SMTP_USER`, `SMTP_PASSWORD`) from local `.env` identically to `google-oauth-secrets`.
6. Update `scripts/k8s-build-images.{ps1,sh}` to pass `--build-arg NEXT_PUBLIC_SITE_URL=$k8sStoreUrl` and `--build-arg NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=$allowDemoPayment` (defaulting to `"true"` in local K8s demo build, overridable via `$env:NEXT_PUBLIC_ALLOW_DEMO_PAYMENT`).

**Step 3: Verify Kustomize rendering**

Run:
```powershell
kubectl kustomize infrastructure/kubernetes/overlays/local | Select-String -Pattern "Access-Control-Allow-Origin|BAKONG_API_URL|process-order-outbox|integration-secrets"
```
Expected: PASS (all patterns present, exit code `0`).

**Step 4: Commit**

```bash
git add infrastructure/kubernetes scripts/k8s-build-images.* scripts/k8s-deploy.*
git commit -m "fix(k8s): sync gateway CORS, PR 30-32 env/secret bindings, demo build args, and outbox CronJob"
```

---

### Task 107: Harden Kubernetes Resilience, Health Probes, SecurityContext, NetworkPolicy & DB Isolation

**Files:**
- Create: `apps/web/app/api/health/route.ts`
- Create: `apps/admin/app/api/health/route.ts`
- Modify: `infrastructure/kubernetes/base/deployments/web.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/admin.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/user-service.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/product-service.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/order-service.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/payment-service.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/notification-service.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/gateway.yaml`
- Create: `infrastructure/kubernetes/base/network/network-policies.yaml`
- Create: `infrastructure/kubernetes/base/autoscaling/hpa.yaml`
- Create: `infrastructure/kubernetes/base/autoscaling/pdb.yaml`
- Modify: `infrastructure/kubernetes/base/kustomization.yaml`
- Modify: `infrastructure/postgres/init/01-init-databases.sql`
- Modify: `infrastructure/kubernetes/base/configmaps/postgres-init-configmap.yaml`
- Test: `apps/web/__tests__/health-route.test.ts`

**Step 1: Write the failing test**

Create `apps/web/__tests__/health-route.test.ts`:

```ts
import { describe, it, expect } from "vitest";
import { GET } from "@/app/api/health/route";

describe("web /api/health route", () => {
  it("returns HTTP 200 without calling backend services", async () => {
    const res = await GET();
    expect(res.status).toBe(200);
    const body = await res.json();
    expect(body).toEqual({ app: "web", status: "healthy" });
  });
});
```

**Step 2: Run test to verify it fails**

Run: `pnpm --filter web test -- __tests__/health-route.test.ts`
Expected: FAIL (`Cannot find module '@/app/api/health/route'`).

**Step 3: Write minimal implementation**

1. Create `apps/web/app/api/health/route.ts` and `apps/admin/app/api/health/route.ts`:

```ts
import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({ app: "web", status: "healthy" }, { status: 200 });
}
```

2. Update `web.yaml` and `admin.yaml` probes to `httpGet: { path: /api/health, port: 3000|3001 }`.
3. Update all 8 stateless deployments (`web`, `admin`, `gateway`, and all 5 Django services) to `strategy: { type: RollingUpdate, rollingUpdate: { maxUnavailable: 0, maxSurge: 1 } }` and add container `securityContext`:

```yaml
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
```

4. Create `infrastructure/kubernetes/base/network/network-policies.yaml`:
   - `postgres-ingress-policy`: allows port `5432` ONLY from pods with `app.kubernetes.io/component: backend-service` (the 5 microservices + CronJobs), blocking `web`/`admin`/`gateway`.
   - `backend-services-ingress-policy`: allows port `8000` ONLY from `gateway` and peer `backend-service` pods.
5. Create `infrastructure/kubernetes/base/autoscaling/hpa.yaml` (`HorizontalPodAutoscaler` targeting `product-service`, `order-service`, `web`, min 1 / max 4, 75% CPU) and `pdb.yaml` (`PodDisruptionBudget`, `minAvailable: 1` for critical services when scaled); register in `kustomization.yaml`.
6. Update `infrastructure/postgres/init/01-init-databases.sql` and `postgres-init-configmap.yaml` to run `REVOKE CONNECT ON DATABASE <db> FROM PUBLIC;` and `GRANT CONNECT ON DATABASE <db> TO <role>;` for each of the 5 databases.

**Step 4: Verify tests and Kustomize render**

Run:
```powershell
pnpm --filter web test -- __tests__/health-route.test.ts
kubectl kustomize infrastructure/kubernetes/overlays/local | Out-Null; Write-Output "KUSTOMIZE_EXIT=$LASTEXITCODE"
```
Expected: PASS (`KUSTOMIZE_EXIT=0`).

**Step 5: Commit**

```bash
git add apps/web/app/api/health apps/admin/app/api/health apps/web/__tests__/health-route.test.ts infrastructure/
git commit -m "feat(k8s): decouple frontend health probes, add RollingUpdate, securityContext, NetworkPolicy, HPA, and Postgres DB isolation"
```

---

### Task 108: Align Docker Compose Runtime, Dynamic Nginx DNS & Background Workers

**Files:**
- Modify: `backend/api-gateway/nginx.conf:20-130`
- Modify: `infrastructure/docker/docker-compose.yml:155-355`
- Modify: `infrastructure/docker/.env.example:1-50`
- Modify: `apps/web/Dockerfile` & `apps/admin/Dockerfile` (add `HEALTHCHECK` or verify build args)

**Step 1: Verify current Compose & Nginx config gaps**

Run: `docker compose -f infrastructure/docker/docker-compose.yml --profile all config --services`
Expected: Lists `postgres`, 5 services, `gateway`, `web`, `admin` (missing `reservation-reaper` and `outbox-worker`).

**Step 2: Write minimal implementation**

1. In `backend/api-gateway/nginx.conf`, convert static `upstream` proxy calls to variable-based targets (`set $user_upstream http://user-service:8000; proxy_pass $user_upstream$request_uri;`) so `resolver 127.0.0.11 valid=5s ipv6=off;` actively re-resolves restarted container IPs without stale 502s.
2. In `infrastructure/docker/docker-compose.yml`:
   - Add `NOTIFICATION_SERVICE_URL=http://notification-service:8000` and `FRONTEND_SITE_URL=${NEXT_PUBLIC_SITE_URL:-http://localhost:3000}` to `user-service`.
   - Align `payment-service` and `notification-service` bind mounts and `--reload` with `user`/`product`/`order` for consistent dev parity.
   - Add two lightweight worker containers sharing the built `product-service` and `order-service` images:
     - `reservation-reaper`: runs `sh -c "while true; do python manage.py release_expired_reservations; sleep 300; done"`
     - `outbox-worker`: runs `sh -c "while true; do python manage.py process_outbox; sleep 15; done"`
   - Update `web` healthcheck to probe `http://127.0.0.1:3000/api/health` and `admin` to `http://127.0.0.1:3001/api/health`.
3. Update `infrastructure/docker/.env.example` to document `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=true`, `KHQR_EXPIRATION_MINUTES=15`, `BAKONG_POLL_COOLDOWN_SECONDS=3`, and `NEXT_PUBLIC_TELEGRAM_URL=https://t.me/clothesconcierge`.

**Step 3: Validate Compose syntax and Nginx config**

Run:
```powershell
docker compose -f infrastructure/docker/docker-compose.yml --profile all config --services
```
Expected: Clean exit `0`, listing `reservation-reaper` and `outbox-worker`.

**Step 4: Commit**

```bash
git add backend/api-gateway/nginx.conf infrastructure/docker/
git commit -m "feat(docker): add dynamic Nginx DNS, compose background reaper/outbox workers, and complete env examples"
```

---

### Task 109: One-Command Idempotent Demo Bootstrap & Seed Hygiene

**Files:**
- Modify: `backend/services/user-service/apps/accounts/management/commands/seed_users.py:60-101`
- Delete: `backend/services/product-service/apps/catalog/management/commands/seed_catalog.py` (consolidate on canonical `seed_products.py`)
- Create: `scripts/bootstrap-demo.ps1`
- Create: `scripts/bootstrap-demo.sh`
- Test: `backend/services/user-service/tests/test_user_service.py`

**Step 1: Write the failing test**

Add to `backend/services/user-service/tests/test_user_service.py`:

```python
from django.core.management import call_command


def test_seed_users_is_idempotent_across_repeated_calls(db):
    call_command("seed_users")
    call_command("seed_users")
    assert User.objects.filter(email="admin@clothes.ec", is_staff=True).exists()
```

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/user-service; pytest -k seed_users_is_idempotent -v; Pop-Location`
Expected: FAIL with `KeyError: 'address'` on the second `call_command("seed_users")`.

**Step 3: Write minimal implementation**

1. In `seed_users.py`, read `addr_data = data["address"]` and `password = data["password"]` without `.pop()` mutating `DEMO_ACCOUNTS`.
2. Delete duplicate `backend/services/product-service/apps/catalog/management/commands/seed_catalog.py` and verify all scripts/docs reference `seed_products`.
3. Create `scripts/bootstrap-demo.ps1` and `scripts/bootstrap-demo.sh` accepting `-Target compose|k8s` (`--target compose|k8s`):
   - Runs `seed_users` in `user-service`
   - Runs `seed_products` in `product-service`
   - Runs `seed_shipping` and `seed_couriers` in `order-service`
   - Verifies `/api/v1/health` and `/api/v1/catalog/products/` return HTTP `200` with >0 products.

**Step 4: Run test to verify pass**

Run: `Push-Location backend/services/user-service; pytest -k seed_users_is_idempotent -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/services/user-service backend/services/product-service scripts/bootstrap-demo.*
git commit -m "feat(devops): fix idempotent seed_users, consolidate product seed, and add 1-command bootstrap-demo scripts"
```

---

## Wave 4: Observability, DevSecOps CI/CD Gates & University Final Release

### Task 110: Propagate `X-Request-ID` Tracing, Structured JSON Logs & Postgres Backup/Restore Scripts

**Files:**
- Modify: `backend/api-gateway/nginx.conf`
- Modify: `infrastructure/kubernetes/base/configmaps/gateway-nginx-configmap.yaml`
- Create: `backend/services/user-service/apps/core/middleware.py` (and identical module in `product`, `order`, `payment`, `notification` services)
- Modify: `backend/services/*/config/settings.py` (register `RequestIDMiddleware` and structured `LOGGING` config)
- Create: `scripts/backup-postgres.ps1` & `scripts/backup-postgres.sh`
- Create: `scripts/restore-postgres.ps1` & `scripts/restore-postgres.sh`
- Test: `backend/services/order-service/tests/test_permissions_and_settings.py`

**Step 1: Write the failing test**

Add to `backend/services/order-service/tests/test_permissions_and_settings.py`:

```python
def test_response_echoes_x_request_id_header(db):
    client = APIClient()
    resp = client.get("/health/", HTTP_X_REQUEST_ID="req-final-demo-123")
    assert resp.status_code == 200
    assert resp["X-Request-ID"] == "req-final-demo-123"
```

**Step 2: Run test to verify it fails**

Run: `Push-Location backend/services/order-service; pytest tests/test_permissions_and_settings.py -k x_request_id -v; Pop-Location`
Expected: FAIL (`KeyError: 'X-Request-ID'`).

**Step 3: Write minimal implementation**

1. Add `proxy_set_header X-Request-ID $request_id;` and `add_header X-Request-ID $request_id always;` to both `nginx.conf` and `gateway-nginx-configmap.yaml`, plus `request_id=$request_id` in `log_format main`.
2. Add lightweight `RequestIDMiddleware` across all 5 microservices that reads incoming `HTTP_X_REQUEST_ID` (or generates `uuid.uuid4().hex`), attaches it to `request.request_id`, echoes `response['X-Request-ID']`, and emits structured JSON request logs (`timestamp`, `level`, `service`, `request_id`, `method`, `path`, `status`, `duration_ms`).
3. Create `scripts/backup-postgres.{ps1,sh}` (runs `pg_dumpall` from Compose or K8s Postgres into timestamped `.sql.gz` under `backups/`, gitignored) and `scripts/restore-postgres.{ps1,sh}` with confirmation prompt.

**Step 4: Run test**

Run: `Push-Location backend/services/order-service; pytest tests/test_permissions_and_settings.py -v; Pop-Location`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/api-gateway/nginx.conf infrastructure/kubernetes/base/configmaps/gateway-nginx-configmap.yaml backend/services/ scripts/backup-postgres.* scripts/restore-postgres.* .gitignore
git commit -m "feat(observability): add X-Request-ID correlation, JSON request logs, and Postgres backup/restore scripts"
```

---

### Task 111: Upgrade GitHub Actions DevSecOps CI/CD (Postgres Tests, `py-common`, Kustomize, Compose & Trivy)

**Files:**
- Modify: `.github/workflows/backend-tests.yml`
- Modify: `.github/workflows/build-images.yml`
- Modify: `backend/services/payment-service/requirements.txt` (remove unused `bakong-khqr>=0.7.0`)
- Modify: `scripts/run_all_tests.py` (include `packages/py-common`)

**Step 1: Verify local `run_all_tests.py` coverage**

Run: `Select-String -Path scripts/run_all_tests.py -Pattern "py-common"`
Expected: No match (currently excluded).

**Step 2: Write minimal implementation**

1. In `.github/workflows/backend-tests.yml`:
   - Add `test-py-common` job running `pytest` inside `packages/py-common`.
   - Add `postgres-integration-smoke` job with `services: postgres: image: postgres:16-alpine` running Django `migrate --noinput` + `pytest` against real PostgreSQL 16 for `product-service` (verifying `select_for_update` row locking and constraints on Postgres) and `order-service`.
2. In `.github/workflows/build-images.yml`:
   - Add `validate-manifests` job running `docker compose -f infrastructure/docker/docker-compose.yml --profile all config --quiet` and `kubectl kustomize infrastructure/kubernetes/overlays/local > /dev/null`.
   - Pass `NEXT_PUBLIC_SITE_URL` and `NEXT_PUBLIC_ALLOW_DEMO_PAYMENT` build args for `web`.
   - Add `aquasecurity/trivy-action@master` step (`severity: CRITICAL,HIGH`, `ignore-unfixed: true`) scanning built images after `docker/build-push-action` (`load: true`).
3. Remove unused `bakong-khqr>=0.7.0` from `backend/services/payment-service/requirements.txt` and add `packages/py-common` to `scripts/run_all_tests.py`.

**Step 3: Run verification locally**

Run: `python scripts/run_all_tests.py`
Expected: ALL 6 Python suites + `packages/py-common` exit `0`.

**Step 4: Commit**

```bash
git add .github/workflows/ backend/services/payment-service/requirements.txt scripts/run_all_tests.py
git commit -m "ci(devsecops): add Postgres CI job, py-common tests, Kustomize/Compose validation, and Trivy scanning"
```

---

### Task 112: Repo Hygiene, Documentation Alignment, Antislop Delivery Gate & `main` Release Verification

**Files:**
- Delete: `apps/web/package-lock.json`
- Create: `LICENSE` (MIT License)
- Modify: `README.md` (fix Django 6.1+ badge, Gateway port `:80` / K8s `:30080`, K8s namespace `ecommerce-microservices`, 1-command `bootstrap-demo` instructions, ADR-001 summary, defense checklist)
- Modify: `docs/plans/task.md` (mark completed tasks)

**Step 1: Clean stale files and align README**

1. Remove tracked `apps/web/package-lock.json` (`git rm apps/web/package-lock.json`).
2. Add standard MIT `LICENSE` at repo root so `README.md` license link resolves.
3. Update `README.md` architecture diagram, badges (`Django 6.1`), access URLs (`http://localhost/api/v1/` for Compose, `http://localhost:30080/api/v1/` for K8s), K8s namespace (`ecommerce-microservices`), and 1-command `bootstrap-demo` usage.

**Step 2: Run Full Verification Suite (Gates 1 to 4 + Antislop Delivery Gate)**

Run:
```powershell
pnpm typecheck
pnpm lint
pnpm test
pnpm build
python scripts/run_all_tests.py
$svcs = @('user-service','product-service','order-service','payment-service','notification-service')
foreach ($s in $svcs) { $env:TESTING='True'; python -B "backend/services/$s/manage.py" makemigrations --check --dry-run }
docker compose -f infrastructure/docker/docker-compose.yml --profile all config --quiet
kubectl kustomize infrastructure/kubernetes/overlays/local | Out-Null
```

Verify live on **both Docker Compose (`compose-dev.ps1 up -All` + `bootstrap-demo.ps1 -Target compose`) and Kubernetes (`k8s-build-images.ps1` + `k8s-deploy.ps1` + `bootstrap-demo.ps1 -Target k8s`)**:
- Guest & authenticated checkout (COD + KHQR refresh + demo verify)
- Customer self-cancel, order history real thumbnails, invoice status accuracy
- Rider GPS link (no crash) + POD OTP delivery completion
- Admin live sales chart, payment filters (`UNPAID`/`PAID`/`REFUNDED`), inventory `?search=` & pagination, persistent courier dispatch, Returns/RMA refund, `⌘K` search, live NotificationBell, and emerald Gateway status badge
- **Antislop Delivery Gate (Blocks 1 to 4):** Confirm zero em dashes in UI, zero undefined CSS tokens, zero dead controls, zero fabricated stats/testimonials, WCAG AA contrast, mobile `390x844` zero overflow, and keyboard `Tab`/`Enter`/`Escape` operation.

**Step 3: Commit & Prepare Release PR (`development` -> `main`)**

```bash
git add -A
git commit -m "chore(release): clean repo hygiene, align README and LICENSE, and verify dual-runtime defense readiness"
```
After all Wave 1 to 4 PRs are merged into `development` and CI is green, open and merge the final release PR from `development` into `main` so `origin/main` reflects the complete University Final build.

---

## Execution Handoff

- **Entry workflow:** `.agent/workflows/execute-plan.md`
- **Execution skill:** `.agent/skills/executing-plans/SKILL.md`
- **Enforced execution model:** `.agent/skills/single-flow-task-execution/SKILL.md`
- **Live tracker:** `docs/plans/task.md` (Tasks 93 to 112)
