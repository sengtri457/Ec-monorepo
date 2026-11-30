# Backend & DevOps Hardening Implementation Plan

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Goal:** Remediate critical security vulnerabilities, concurrency/inventory bugs, configuration overrides, and Docker/Kubernetes/CI drift across the 5 Django microservices, Nginx gateway, Next.js container builds, Kubernetes manifests, and GitHub Actions workflows while preserving simple local Docker Desktop & capstone workflows.

**Architecture:** Harden inter-service/admin permissions (`hmac.compare_digest` + empty-key guard), lock down auth/IDOR/mass-assignment in `user-service`, `notification-service`, and `payment-service`, enforce authoritative pricing and row-locked stock reservation lifecycles across `product-service` and `order-service`, switch containers to non-root Gunicorn + multi-stage Next.js builds, and clean up K8s/CI drift.

**Tech Stack:** Django 6.1 / DRF, PyJWT, Gunicorn, Nginx, Next.js 16 (standalone), pnpm 10, Docker Compose, Kubernetes Kustomize, Ruff, GitHub Actions.

---

## Approved Scope & Decisions

- **Legacy Monolith (`backend/ecommerce-django-backend`)**: Keep running in `.github/workflows/backend-tests.yml` as an archived passing reference.
- **Duplicate Top-Level K8s & Broken Monitoring Stubs**: Delete duplicate top-level Kubernetes manifests (`infrastructure/kubernetes/{namespace.yaml,configmaps/,secrets/,deployments/,services/,ingress/}`) and un-wired `infrastructure/monitoring/` stubs; update `backend/services/README.md` to use `kubectl apply -k infrastructure/kubernetes/overlays/local`.
- **K8s Demo Payment Verification**: Set `ALLOW_DEMO_PAYMENT_VERIFICATION: "false"` in `infrastructure/kubernetes/base/configmaps/services-config.yaml` and patch to `"true"` in `infrastructure/kubernetes/overlays/local/` (still requiring `X-Order-Token` or order-owner JWT proof).

---

### Task 35: Shared Settings, Test Guard, and Security Utilities (All 5 Microservices)

**Files:**
- Modify: `backend/services/user-service/config/settings.py`
- Modify: `backend/services/product-service/config/settings.py`
- Modify: `backend/services/order-service/config/settings.py`
- Modify: `backend/services/payment-service/config/settings.py`
- Modify: `backend/services/notification-service/config/settings.py`
- Modify: `backend/services/product-service/apps/core/permissions.py`
- Modify: `backend/services/order-service/apps/core/permissions.py`
- Modify: `backend/services/payment-service/apps/core/permissions.py`
- Modify: `backend/services/notification-service/apps/core/permissions.py`
- Modify: `backend/services/product-service/apps/core/admin_permissions.py`
- Modify: `backend/services/order-service/apps/core/admin_permissions.py`
- Create: `backend/services/notification-service/apps/core/admin_permissions.py`

**Steps:**
1. Write failing tests verifying empty `X-Internal-Service-Key` headers are rejected by `IsAdminOrStaffUser` even when `INTERNAL_SERVICE_KEY` env var is empty, and `payment-service` / `notification-service` select SQLite when `TESTING=True` regardless of `DB_HOST`.
2. Move `import sys` to top, compute `is_test` before `load_dotenv(..., override=False)` (only loading `.env` when `not is_test`), add `is_test` guard to `payment-service` and `notification-service`, restrict `CORS_ALLOW_ALL_ORIGINS` and `BrowsableAPIRenderer` to `DEBUG`, and configure `INTERNAL_SERVICE_KEY`/`JWT_SECRET_KEY`/`ALLOW_DEMO_PAYMENT_VERIFICATION`.
3. Update `IsInternalService` and `IsAdminOrStaffUser` to use `has_valid_internal_key(request)` with `hmac.compare_digest` and non-empty checks.
4. Run `python scripts/run_all_tests.py` and `makemigrations --check --dry-run` across all 5 services.
5. Commit.

---

### Task 36: `user-service` Authentication & Access Control

**Files:**
- Modify: `backend/services/user-service/apps/accounts/serializers.py`
- Modify: `backend/services/user-service/apps/accounts/views.py`
- Modify: `backend/services/user-service/tests/test_user_service.py`

**Steps:**
1. Write failing tests for Google raw-email rejection (`400`), mismatched `aud` `id_token` rejection (`400`), `PATCH /api/v1/users/me/` `is_staff` mass-assignment protection, and `GET /api/v1/users/<id>/` IDOR blocking (`403`).
2. Lock down `GoogleAuthSerializer`, enforce `aud`/`email_verified` and generic error responses in `GoogleAuthView`, lock `read_only_fields` on `UserDetailSerializer`, restrict `UserDetailView` to owner or staff, and sanitize non-debug `/health/` DB errors.
3. Run `pytest` in `backend/services/user-service` and verify all pass.
4. Commit.

---

### Task 37: `product-service` Reservation Locking & Pricing Truth

**Files:**
- Create: `backend/services/product-service/apps/inventory/services.py`
- Modify: `backend/services/product-service/apps/inventory/serializers.py`
- Modify: `backend/services/product-service/apps/inventory/views.py`
- Modify: `backend/services/product-service/apps/inventory/management/commands/release_expired_reservations.py`
- Modify: `backend/services/product-service/tests/test_product_service.py`
- Modify: `backend/services/product-service/tests/test_admin_inventory.py`

**Steps:**
1. Write failing tests verifying reservation items include `unit_price`/`product_title`, `ConfirmStockReservationView` rejects `EXPIRED` reservations (`400`), double-release is idempotent, and invalid `limit` returns `400`.
2. Implement `ReservationService` with `select_for_update()` inside `transaction.atomic()`, enrich `StockReservationItemSerializer`, refactor views and `release_expired_reservations` command to share `ReservationService`, check `variant.is_active and variant.product.is_active`, and validate `limit`.
3. Run `pytest` in `backend/services/product-service` and verify all pass.
4. Commit.

---

### Task 38: `order-service` Server-Side Pricing, COD Stock Confirm & Rider Security

**Files:**
- Modify: `backend/services/order-service/apps/cart/views.py`
- Modify: `backend/services/order-service/apps/orders/models.py`
- Create: `backend/services/order-service/apps/orders/migrations/0004_deliveryshipment_rider_token.py`
- Modify: `backend/services/order-service/apps/orders/fulfillment.py`
- Modify: `backend/services/order-service/apps/orders/serializers.py`
- Modify: `backend/services/order-service/apps/orders/services.py`
- Modify: `backend/services/order-service/apps/orders/views.py`
- Modify: `backend/services/order-service/apps/orders/urls.py`
- Modify: `backend/services/order-service/tests/test_order_service.py`
- Modify: `backend/services/order-service/tests/test_admin_orders.py`
- Modify: `backend/services/order-service/apps/orders/tests/test_delivery_api.py`

**Steps:**
1. Write failing tests for tampered checkout `unit_price` rejection, external `X-Skip-Stock-Reservation` rejection, COD stock confirmation, `AdminOrderStatusUpdateView` PAID stock confirm + notification, `RiderLocationUpdateView` `X-Rider-Token`/admin requirement, and `PublicDeliveryTrackingView` PII omission.
2. Remove hardcoded JWT secret fallback in `cart/views.py`, add `rider_token` migration on `DeliveryShipment`, enforce authoritative pricing from `product-service` reservation response in `CheckoutService`, confirm COD stock in `CheckoutView`, fix `AdminOrderStatusUpdateView` & `AdminOrderListView` `limit`/`offset`, add `InternalOrderSummaryView`, and secure `RiderLocationUpdateView` + `PublicDeliveryTrackingView`.
3. Run `pytest` and `makemigrations --check --dry-run` in `backend/services/order-service`.
4. Commit.

---

### Task 39: `payment-service` Verification & Order Sync Integrity

**Files:**
- Modify: `backend/services/payment-service/apps/payments/serializers.py`
- Modify: `backend/services/payment-service/apps/payments/client.py`
- Modify: `backend/services/payment-service/apps/payments/views.py`
- Modify: `backend/services/payment-service/tests/test_payment_service.py`

**Steps:**
1. Write failing tests for tampered payment amount (`400`), fail-closed `PaymentVerifyView` when `DEBUG=False`, rollback/`502` when `OrderServiceClient.notify_order_paid()` fails, `IsInternalService` on `/internal/payments/callback/`, and authorization on payment detail/order endpoints.
2. Add `min_value` validation, `OrderServiceClient.get_order_summary`, order amount/ownership checks, `select_for_update()` + atomic rollback on `notify_order_paid` failure, and `IsInternalService` on `PaymentCallbackView`.
3. Run `pytest` in `backend/services/payment-service`.
4. Commit.

---

### Task 40: `notification-service` Privacy Guard & Delivery Hook

**Files:**
- Modify: `backend/services/notification-service/apps/notifications/views.py`
- Modify: `backend/services/notification-service/tests/test_notification_service.py`

**Steps:**
1. Write failing tests verifying unauthenticated `/api/v1/notifications/` returns `403`, customer JWT sees only own notifications, and Telegram/SMTP dispatch error records `FAILED`.
2. Protect `NotificationListView` / `NotificationDetailView` and implement optional Telegram/SMTP dispatch hooks with local fallback.
3. Run `pytest` in `backend/services/notification-service`.
4. Commit.

---

### Task 41: Frontend Token Forwarding & Verification Scripts Alignment

**Files:**
- Modify: `apps/web/lib/api.ts`
- Modify: `apps/web/components/KhqrModal.tsx`
- Modify: `apps/web/app/checkout/page.tsx`
- Modify: `apps/web/app/rider/[trackingNumber]/page.tsx`
- Modify: `scripts/verify_security_hardening.py`
- Modify: `scripts/verify_delivery_pipeline.py`
- Modify: `scripts/verify_e2e_pipeline.py`

**Steps:**
1. Update `submitOrderCheckout`, `KhqrModal`, and `checkout/page.tsx` to pass `guestAccessToken` via `X-Order-Token` during `verifyPayment`, and update `apps/web/app/rider/[trackingNumber]/page.tsx` to forward `?token=` as `X-Rider-Token` (and update/add frontend unit tests if applicable).
2. Update verification scripts to match hardened checkout, payment verify, and rider token contracts.
3. Run `pnpm typecheck`, `pnpm lint`, `pnpm test`, `pnpm build`.
4. Commit.

---

### Task 42: API Gateway, Dockerfiles, Docker Compose & Kubernetes Hardening

**Files:**
- Modify: `backend/api-gateway/nginx.conf`
- Modify: `infrastructure/kubernetes/base/configmaps/gateway-nginx-configmap.yaml`
- Modify: `.dockerignore`
- Modify: `backend/services/*/requirements.txt` (5 files)
- Modify: `backend/services/*/Dockerfile` (5 files)
- Modify: `apps/web/Dockerfile`
- Modify: `apps/admin/Dockerfile`
- Modify: `infrastructure/docker/docker-compose.yml`
- Modify: `infrastructure/docker/.env.example`
- Modify: `scripts/k8s-build-images.ps1`
- Modify: `scripts/k8s-build-images.sh`
- Create: `infrastructure/kubernetes/base/cronjobs/reap-expired-reservations.yaml`
- Create: `infrastructure/kubernetes/overlays/local/patches/services-config-demo.yaml`
- Modify: `infrastructure/kubernetes/base/kustomization.yaml`
- Modify: `infrastructure/kubernetes/overlays/local/kustomization.yaml`
- Modify: `infrastructure/kubernetes/base/configmaps/services-config.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/payment-service.yaml`
- Modify: `infrastructure/kubernetes/base/deployments/order-service.yaml`
- Delete: `infrastructure/kubernetes/{namespace.yaml,configmaps/,secrets/,deployments/,services/,ingress/}` and `infrastructure/monitoring/`
- Modify: `backend/services/README.md`

**Steps:**
1. Harden Nginx configs (`X-Skip-Stock-Reservation ""`, `X-Rider-Token` forwarding, `client_max_body_size 10m;`, `X-Frame-Options: DENY` in K8s ConfigMap, remove dead `admin_frontend`).
2. Harden `.dockerignore`, backend `requirements.txt`/`Dockerfile`s (non-root `gunicorn`), and multi-stage `apps/web/Dockerfile` & `apps/admin/Dockerfile`.
3. Update `docker-compose.yml`, `k8s-build-images.*`, K8s `CronJob`, `services-config.yaml` + local demo patch, remove legacy top-level K8s & broken monitoring manifests, and update `backend/services/README.md`.
4. Validate `docker compose --profile all config --quiet` and `kubectl kustomize` on both `base` and `overlays/local`.
5. Commit.

---

### Task 43: CI/CD & Static Analysis Tightening

**Files:**
- Modify: `ruff.toml`
- Modify: `.github/workflows/security-scan.yml`
- Modify: `.github/workflows/backend-tests.yml`
- Modify: `.github/workflows/build-images.yml`
- Modify: any Python files in `backend/` or `scripts/` with `F401`/`F841`/`E722`/`E402` violations

**Steps:**
1. Tighten `ruff.toml` (`F401`, `F841`, `E722`, `E402` enabled, `scripts/**` included) and resolve any lint violations.
2. Remove `|| true` on `pip-audit` in `security-scan.yml`, add `makemigrations --check --dry-run` to `backend-tests.yml`, and add `web`/`admin` to `build-images.yml`.
3. Run full verification suite (`run_all_tests.py`, `makemigrations --check`, `pnpm typecheck/lint/test/build`, `docker compose config`, `kubectl kustomize`).
4. Commit.
