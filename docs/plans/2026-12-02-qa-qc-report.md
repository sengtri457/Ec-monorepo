# Senior QA/QC Audit & Test Execution Report — `ec-monorepo`

**Date:** 2026-12-03 (Initial Audit: 2026-12-02; Remediation & Re-Verification: 2026-12-03)  
**Branch:** `qa/full-system-audit` (branched from `docs/init-monorepo-readmes` at `f3acf2a`)  
**QA Role:** Senior QA/QC Tester (SDET / Gatekeeper — full-spectrum audit, regression tests, remediation & Gate 1–4 sign-off)  
**Overall Release Recommendation:** **GO (Conditional on remaining P3 backlog items tracked below)** — All **P1 (5/5)** and **P2 (10/10)** defects discovered across Gates 1–4 (plus Gunicorn `HOME=/tmp` & `py_common` hardening) have been remediated with TDD regression tests and verified passing across unit, static/build, live Docker Compose gateway, and live Chromium browser E2E flows.

---

## 1. Executive Test Execution Matrix (Post-Remediation Final Run)

| Gate | Scope | Status | Observed Evidence |
| :--- | :--- | :---: | :--- |
| **Gate 1** | Frontend Typecheck (`pnpm turbo run typecheck`) | **PASS** | `4/4` tasks passed cleanly from deleted `.next/types` via `next typegen && tsc --noEmit` (`web` also re-verified after final `KhqrModal.tsx` fix). |
| **Gate 1** | Frontend Lint (`pnpm turbo run lint`) | **PASS** | `3/3` tasks (`@ec/map-basemap`, `web`, `admin`) passed (`web` re-verified after final edit). |
| **Gate 1** | Frontend Production Build (`pnpm turbo run build`) | **PASS** | `2/2` Next.js production builds (`apps/web`, `apps/admin`) passed (`web` re-built after `KhqrModal.tsx` fix). |
| **Gate 1** | Django Migration Drift (`makemigrations --check --dry-run`) | **PASS** | `No changes detected` across all 5 microservices (`EXIT=0` each). |
| **Gate 1** | Security & Dependency Audit (`pnpm audit --prod`) | **PASS** | `No known vulnerabilities found` (`--audit-level=high`). Zero tracked `.env` secrets. |
| **Gate 2** | Frontend & Package Unit Tests (`vitest`, `node --test`) | **PASS** | **52/52** passing: `@ec/map-basemap` **18/18** (5 suites), `apps/admin` **8/8** (3 files), `apps/web` **26/26** (5 files). |
| **Gate 2** | Microservice & Python Unit Tests (`pytest`) | **PASS** | **112/112** passing: `user` **19/19**, `product` **19/19**, `order` **33/33**, `payment` **16/16**, `notification` **6/6** (**93/93** microservices); `packages/py-common` **4/4**; `ecommerce-django-backend` **15/15**. |
| **Gate 3** | Docker Compose Stack, E2E Scripts & Adversarial API QA | **PASS** | Rebuilt all 5 service images (`HOME=/tmp` fixed Gunicorn socket error) + `gateway`; all 7 containers healthy. `test_live_gateway.py`, `verify_e2e_pipeline.py`, `verify_admin_pipeline.py`, `verify_delivery_pipeline.py`, `verify_security_hardening.py` (**6/6**), and `adversarial_api_qa.py` all exited **0**. |
| **Gate 4** | Live Browser UI E2E (`apps/web:3000`, `apps/admin:3001`) | **PASS** | Verified in Chromium across desktop (`1264.67px`) & mobile (`390x844`): Storefront catalog (24 products, 26 images, 0 broken), cart, login, COD & KHQR full checkout + Bakong simulate (`201`/`200`) -> `/invoice/[id]`, tracking, Admin RBAC/overview (`Gateway (Port 80): Connected`), products/taxonomy, orders, inventory (107 SKUs), MapLibre dispatch (`0` console/CORS errors). |

---

## 2. Automated Regression Tests Added (Gates 2B & Remediation TDD)

1. **`apps/web/__tests__/lib-core.test.ts`** (14 Vitest tests)
   - `validateCustomer`, EMVCo `khqr` generation/checksums, `apiClient` auth/`401`/HTTP `204 No Content`, and exact `getOrderById` lookup without stale `last_order` fallback.
2. **`apps/web/__tests__/KhqrModal.test.tsx`** (1 Vitest test)
   - Verifies `KhqrModal` renders an accessible error alert (`role="alert"`) and stays open without calling `onSuccess` when `verifyPayment` rejects.
3. **`apps/admin/__tests__/admin-api.test.ts`** (4 Vitest tests) & **`apps/admin/__tests__/ProductForm.test.tsx`** (1 Vitest test)
   - `adminApiClient` bearer token, `401` handling, HTTP `204` parsing on `deleteAdminProduct`, query filter serialization, and taxonomy options alignment.
4. **`packages/py-common/tests/test_py_common.py`** (4 Pytest tests)
   - JWT roundtrip + required `token_type` claim enforcement, KHQR CRC-16/TLV/checksum, and `IsInternalService` fail-closed key validation.
5. **Microservice TDD Regression Additions (`order-service`, `payment-service`, `user-service`)**
   - `order-service`: `test_admin_rejects_updating_cancelled_order_status`, `test_checkout_cod_fails_when_confirm_stock_fails`, `test_cors_preflight_allows_order_and_rider_tokens`.
   - `payment-service`: `test_khqr_generate_rejects_invalid_and_non_positive_amounts`, `test_cors_preflight_allows_x_order_token_header`.
   - `user-service`: `test_user_registration_success` updated to assert persistence of `first_name` and `last_name`.

---

## 3. Defect Register & Resolution Status

### P1 — High Severity (All Resolved)

1. **`QA-BUG-001` [RESOLVED]: Admin Product Taxonomy Inverted vs Storefront & Backend**
   - Updated `apps/admin/components/products/ProductForm.tsx` (`department`: `clothes`/`shoes`/`accessories`/`all`; `audience`: `all`/`men`/`women`/`kids`/`unisex`) and `apps/admin/app/products/page.tsx` department tabs. Verified via Vitest (`ProductForm.test.tsx`) and Admin browser QA.
2. **`QA-BUG-002` [RESOLVED]: `KhqrModal` Marked Failed Payment Verification as Paid**
   - Removed optimistic `setIsPaid(true)`/`onSuccess` from `catch` in `apps/web/components/KhqrModal.tsx`; added `verifyError` alert state. Verified via `KhqrModal.test.tsx`.
3. **`QA-BUG-003` [RESOLVED]: Unconfigured Remote Images in `apps/web` Crashed `<Image>`**
   - Configured `images.remotePatterns` (`https://**`, `http://localhost`) in `apps/web/next.config.ts`. Verified via browser QA (`0` broken images).
4. **`QA-BUG-004` [RESOLVED]: Frontend API Clients Crashed on HTTP `204 No Content`**
   - Handled `status === 204 || status === 205 || content-length === "0"` in `apps/web/lib/apiClient.ts` and `apps/admin/lib/adminApiClient.ts` before `res.json()`. Verified via unit tests and `verify_admin_pipeline.py` DELETE flow.
5. **`QA-BUG-018` [RESOLVED — Gate 4 Discovery]: Browser KHQR Payments Blocked by CORS Preflight (`x-order-token`)**
   - Extended `CORS_ALLOW_HEADERS` with `x-order-token`, `x-session-key`, `x-rider-token` in `backend/services/payment-service/config/settings.py` and `backend/services/order-service/config/settings.py`. Verified via pytest preflight tests and full browser KHQR payment + invoice flow (`200`/`201`).

### P2 — Medium Severity (All Resolved)

6. **`QA-BUG-005` [RESOLVED]: `AdminOrderStatusUpdateView` Revived `CANCELLED` Orders**
   - Blocked all status/payment mutations on already-`CANCELLED` orders (`400 ORDER_ALREADY_CANCELLED`) in `backend/services/order-service/apps/orders/views.py`.
7. **`QA-BUG-006` [RESOLVED]: `CheckoutView` (`COD`) Ignored `confirm_stock()` Failure**
   - Added fail-closed rollback (`release_stock`, delete uncommitted COD order, return `400 STOCK_CONFIRM_FAILED`) in `backend/services/order-service/apps/orders/views.py`.
8. **`QA-BUG-007` [RESOLVED]: `KHQRGenerateView` Crashed `500` on Non-Numeric & Accepted Negative Amounts**
   - Added `Decimal` / finite / `> 0` / currency (`USD`/`KHR`) validation returning `400` in `backend/services/payment-service/apps/payments/views.py`.
9. **`QA-BUG-008` [RESOLVED]: `UserRegistrationSerializer` Dropped `first_name` / `last_name`**
   - Added `'first_name', 'last_name'` to `Meta.fields` in `backend/services/user-service/apps/accounts/serializers.py`.
10. **`QA-BUG-009` [RESOLVED]: `apps/web` Typecheck Failed Before `.next/types` Generation**
    - Updated `typecheck` scripts in `apps/web/package.json` and `apps/admin/package.json` to `"next typegen && tsc --noEmit"` and fixed missing `streetAddress` in `apps/web/__tests__/lib-core.test.ts`.
11. **`QA-BUG-010` [RESOLVED]: Local Order Lookup Fallback Returned Stale Order**
    - Removed `lastOrder` fallback for unmatched IDs in `apps/web/lib/orders.ts`.
12. **`QA-BUG-011` [RESOLVED]: Admin Dispatch Masked API Errors & Re-Opened Dock Loop**
    - Removed fake success UI update in `handleAssignOrder` catch block, added `role="alert"` error banner, and guarded `queryOrder` initialization with `handledQueryOrderRef` in `apps/admin/app/dispatch/page.tsx`.
13. **`QA-BUG-012` [RESOLVED]: E2E Verification Scripts Assumed `products[0]` Stock & `< $100` Price**
    - Updated `test_live_gateway.py`, `scripts/verify_e2e_pipeline.py`, and `scripts/verify_delivery_pipeline.py` to select in-stock variants dynamically (and `< $100` for provincial rate checks).
14. **`QA-BUG-019` [RESOLVED — Gate 4 Discovery]: Admin Gateway Health Badge Showed Offline (`nginx.conf` CORS)**
    - Added CORS headers and `OPTIONS -> 204` handling on `/api/v1/health` in `backend/api-gateway/nginx.conf`. Verified in Admin UI (`Gateway (Port 80): Connected`).
15. **`QA-BUG-020` [RESOLVED — Gate 4 Discovery]: `KhqrModal` Simulate Button Rendered Invisible White-on-White**
    - Replaced undefined `bg-forest`/`text-paper` utility classes with `bg-emerald-700 hover:bg-emerald-800 text-white` in `apps/web/components/KhqrModal.tsx`. Verified visually in Chromium.

### P3 — Low Severity (Hardened & Remaining Non-Blocking Backlog)

16. **`QA-BUG-013` [RESOLVED — Security Hardening]: `packages/py-common` Hardcoded Fallback & Typeless JWT**
    - Hardened `packages/py-common/py_common/permissions.py` (`hmac.compare_digest`, fail-closed when unset) and `auth.py` (require `token_type == expected_type`). *(Remaining cleanup: either adopt `py_common` across services or align `py_common.khqr` Tag 29/MCC with `payment-service` or archive unused helpers).*
17. **`QA-BUG-016` [RESOLVED]: Gunicorn Control Socket Permission Error (`HOME=/nonexistent`)**
    - Added `HOME=/tmp` to `ENV` across all 5 service `Dockerfile`s.
18. **`QA-BUG-014` [BACKLOG]: Admin Login Pre-fills Demo Credentials in Client State** (`apps/admin/app/login/page.tsx`) — consider gating behind `NODE_ENV !== 'production'`. *(Minor UI note from Gate 4: Admin gateway health pill styling remains coral-tinted even when showing `Gateway (Port 80): Connected`).*
19. **`QA-BUG-015` [BACKLOG]: `apps/web/lib/apiClient.ts` Default Fallback Port (`:8000`)** — align fallback to `http://localhost/api/v1` when env unset, matching `adminApiClient.ts`.
20. **`QA-BUG-017` [BACKLOG]: `AuthContext` Offline Mock Fallback on Demo Login Failure** (`apps/web/context/AuthContext.tsx`).

---

## 4. Final QA Sign-Off

- **Release Decision:** **APPROVED FOR MERGE / DEPLOYMENT PREP** on branch `qa/full-system-audit` (remaining 3 P3 backlog hygiene items documented above and non-blocking for staging/demo rollout).
