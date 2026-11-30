# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and groups entries generated from Conventional Commits.

## [Unreleased] - 2026-11-30 (`docs/init-monorepo-readmes`)

### Documentation
- **Comprehensive Monorepo Documentation Suite**:
  - **Root (`README.md`)**: Complete architectural overview, system diagram, monorepo directory layout, quick-start guide across Docker Compose, Turborepo, and Kubernetes, testing matrix, and security guardrails.
  - **Applications (`apps/admin/README.md`)**: Operational management and fleet dispatch portal guide, dark-mode vector map integration, courier GPS dispatch links, order lifecycle controls, and environment configuration.
  - **Infrastructure (`infrastructure/README.md`)**: Dual-profile Docker Compose environment guide (`core` vs `all`), Kubernetes Kustomize manifests, multi-tenant database provisioning, and healthcheck architectures.
  - **Shared Packages (`packages/`)**: Dedicated documentation for `@ec/map-basemap` (MapLibre vector maps & Cambodia geodetics), `@ec/types` (TypeScript contracts and domain models), `@ec/typescript-config` (shared tsconfigs), and enhanced `@ec/py-common` (JWT, KHQR EMVCo, HMAC permissions, standardized responses).
  - **Microservices (`backend/services/`)**: Detailed READMEs for all 5 decoupled Django microservices (`user-service`, `product-service`, `order-service`, `payment-service`, `notification-service`) detailing API endpoints, security mechanisms, environment variables, and test commands.

### Security & Bug Fixes
- **User Service (`GoogleAuthView` & `RefreshTokenSerializer`)**: Enforce `user.is_active` validation in `GoogleAuthView` (rejecting deactivated accounts with HTTP `403 FORBIDDEN`) and `RefreshTokenSerializer` (raising validation error), preventing suspended users from bypassing account deactivation via OAuth or token refresh.
- **Order Service (`OrderDetailDeliveryView`)**: Replace loose token check with centralized `_is_order_authorized` helper. Require non-empty tokens and constant-time `hmac.compare_digest` to eliminate null token bypass vulnerabilities (`None != None`) and timing side-channels; permit staff and internal service keys to view delivery info.
- **Order Service (`InternalOrderStatusUpdateView` & `AdminOrderStatusUpdateView`)**: Block status and payment transitions on `CANCELLED` orders (`HTTP 400 ORDER_ALREADY_CANCELLED`). Verify `ProductServiceClient.confirm_stock()` returns `True` before transitioning to `PAID` and creating shipments, preventing ghost shipments without reserved inventory.
- **Payment Service (`PaymentCreateView` & `PaymentOrderByUUIDView`)**: Block initiating payments for orders in `CANCELLED`, `DELIVERED`, or `REFUNDED` statuses (`HTTP 400 INVALID_ORDER_STATUS`). Authorize callers with `_authorize_payment_order` before returning `404` in `PaymentOrderByUUIDView`, preventing unauthorized order payment existence enumeration.
- **Notification Service (`_scoped_notification_queryset`)**: Safely handle tokens without a `user_id` claim by returning an empty queryset (`Notification.objects.none()`), preventing information disclosure of guest checkout notifications.

### Security (Previous Baseline)
- **Shared Django Settings & Internal Auth (`239c4ef`)**: Compute `is_test` before conditional `.env` loading (`override=False`), enforce `is_test` SQLite isolation across all 5 microservices, gate `CORS_ALLOW_ALL_ORIGINS` and DRF `BrowsableAPIRenderer` behind `DEBUG`, remove hardcoded `INTERNAL_SERVICE_KEY` / `JWT_SECRET_KEY` fallbacks, and enforce constant-time `hmac.compare_digest` checks in `IsInternalService` and `IsAdminOrStaffUser`.
- **User Service (`e1eed13`, follow-up review fix)**: Require real Google `code` or `id_token` validation in `GoogleAuthView` with `aud` and truthy `email_verified` verification across both code and ID token flows, mark `is_staff`/`is_active` read-only on `UserDetailSerializer`, add `IsSelfOrAdmin` IDOR protection on `UserDetailView`, and hide raw database exception details from `/health/` when `not DEBUG`.
- **Product Service (`dae2e58`)**: Introduce atomic row-locked `ReservationService` (`select_for_update()`), block confirming `RELEASED`/`EXPIRED` or past-`expires_at` reservations, reject inactive products/variants at reservation time, validate admin movement `limit`, and sanitize `/health/`.
- **Order Service (`185491d`, follow-up review fix)**: Enforce authoritative pricing and catalog fields from `product-service` during checkout, restrict `X-Skip-Stock-Reservation` to `DEBUG` + valid `X-Internal-Service-Key`, remove hardcoded JWT fallback secret from `cart`, confirm stock on COD checkout and admin `PAID` transitions, introduce sanitized `PublicDeliveryShipmentSerializer`, restrict `rider_token` exposure to admin/internal `AdminDeliveryShipmentSerializer` (omitting it from customer `/orders/<num>/delivery/`), remove `X-Session-Key` order lookup fallback, and protect `RiderLocationUpdateView` with `X-Rider-Token` or admin credentials plus coordinate bounds validation.
- **Payment Service (`064d3b5`)**: Bind payments to authoritative `order-service` summaries (`/internal/orders/<id>/summary/`), reject non-positive/tampered amounts (`min_value=0.01`), enforce JWT or `X-Order-Token` ownership checks across payment create/detail/status/verify endpoints, gate public verification on `ALLOW_DEMO_PAYMENT_VERIFICATION` / `DEBUG`, roll back payment completion with HTTP `502` if order notification fails, and enforce `IsInternalService` on callbacks.
- **Notification Service (`54c92f2`)**: Require `IsAuthenticatedOrInternalService` and scope notification list/detail queries by caller identity, wire Telegram Bot API and SMTP dispatch hooks (marking failures `FAILED`), and sanitize `/health/`.
- **API Gateway & Secrets (`39c0646`)**: Strip spoofable `X-Skip-Stock-Reservation` header and forward `X-Rider-Token` in Nginx gateway configs, add `X-Frame-Options: DENY` and `client_max_body_size 10m`, and exclude `.env` / `*.sqlite3` / `.next` artifacts in `.dockerignore`.

### Changed
- **Frontend & Verification Scripts (`b16212b`, follow-up review fix)**: Forward `X-Order-Token` on `checkPaymentStatus`, `verifyPayment`, `fetchOrderDetail` (both `/orders/` and `/payments/order/`), and `KhqrModal`; forward `X-Rider-Token` in `updateRiderLocation` / `/rider/[trackingNumber]`; expose copyable courier GPS tracking link with `rider_token` on the admin order detail view; remove unused `API_BASE` import in `AuthContext.tsx`; add Vitest token-forwarding coverage; and update `scripts/verify_*.py` and `test_live_gateway.py` with full auth headers and fail-closed checks.
- **Containers, Compose & Kubernetes (`39c0646`)**: Switch all 5 microservice Dockerfiles to non-root `app` user running `gunicorn`, convert `apps/web` and `apps/admin` Dockerfiles to multi-stage `node:22-alpine` + `pnpm@10.30.0` builds, add Python/Nginx/Next.js healthchecks and `service_healthy` dependencies in `docker-compose.yml` with isolated `ec-web-compose`/`ec-admin-compose` tags, add Kustomize CronJob `reap-expired-reservations`, set `ALLOW_DEMO_PAYMENT_VERIFICATION: "false"` in Kustomize `base` with `"true"` patch in `overlays/local`, and update build scripts and docs.
- **CI/CD & Lint (`9a7b09c`)**: Tighten `ruff.toml` (enforce `F401`, `F841`, `E722`, `E402` on active microservices, `packages/py-common`, and `scripts/`), fail CI on `pip-audit` vulnerabilities in `security-scan.yml`, run `makemigrations --check --dry-run` in `backend-tests.yml`, and build `web`/`admin` container images in `build-images.yml`.

### Removed
- **Infrastructure Cleanup (`39c0646`)**: Remove duplicate top-level Kubernetes manifests (`infrastructure/kubernetes/{namespace.yaml,configmaps,secrets,deployments,services,ingress}`) and un-wired monitoring manifests (`infrastructure/monitoring/`).

## [Previous Baseline] - 2026-11-28 (`d8c5902` and earlier)

### Added
- `d8c5902`: Hardened Kubernetes health probes and dual-profile Docker Compose suite.
- `9abdb64`..`e1cc040`: DevSecOps CI pipelines for backend pytest matrix, frontend Turbo CI, Gitleaks/Dependency/Ruff scans, and Docker image builds.
