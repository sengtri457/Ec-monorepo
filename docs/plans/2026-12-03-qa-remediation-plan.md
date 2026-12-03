# QA/QC Remediation Implementation Plan

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Goal:** Remediate all P1 and P2 defects uncovered during the 2026-12-02 Senior QA/QC audit using strict TDD (failing test -> minimal fix -> passing verification), re-run Gates 1–4, update the QA report, and commit on `qa/full-system-audit`.

**Architecture:** Sequential task-by-task execution across frontend (`apps/admin`, `apps/web`), backend microservices (`order-service`, `payment-service`, `user-service`), shared library (`packages/py-common`), and CI/verification tooling.

**Tech Stack:** Next.js 16, React 19, TypeScript 5, Vitest 5, Django 6, DRF, Pytest 9, Docker Compose.

---

### Task 62: Fix Admin Product Taxonomy (`QA-BUG-001`)
- **Modify:** `apps/admin/components/products/ProductForm.tsx`, `apps/admin/app/products/page.tsx`
- **Test:** `apps/admin/__tests__/ProductForm.test.tsx`
- Align `department` (`clothes`, `shoes`, `accessories`, `all`) and `audience` (`all`, `men`, `women`, `kids`, `unisex`) with `product-service` & `apps/web`.

### Task 63: Fix `KhqrModal` Fail-Closed Error Handling & Web Remote Images (`QA-BUG-002`, `QA-BUG-003`)
- **Modify:** `apps/web/components/KhqrModal.tsx`, `apps/web/next.config.ts`
- **Test:** `apps/web/__tests__/KhqrModal.test.tsx`
- Surface verification errors instead of calling `setIsPaid(true)`/`onSuccess`; configure `images.remotePatterns` in `apps/web/next.config.ts`.

### Task 64: Fix HTTP `204 No Content` API Client Parsing & Order Lookup Fallback (`QA-BUG-004`, `QA-BUG-010`)
- **Modify:** `apps/admin/lib/adminApiClient.ts`, `apps/web/lib/apiClient.ts`, `apps/web/lib/orders.ts`
- **Test:** `apps/admin/__tests__/admin-api.test.ts`, `apps/web/__tests__/lib-core.test.ts`
- Safely handle `204` / empty body without throwing `SyntaxError`; return `undefined` when `getOrderById` finds no match.

### Task 65: Fix `order-service` Cancelled Order Revival & COD Stock Confirm Guard (`QA-BUG-005`, `QA-BUG-006`)
- **Modify:** `backend/services/order-service/apps/orders/views.py`
- **Test:** `backend/services/order-service/tests/test_admin_orders.py`, `backend/services/order-service/tests/test_order_service.py`
- Reject all `AdminOrderStatusUpdateView` updates on `CANCELLED` orders (`400 ORDER_ALREADY_CANCELLED`); guard `CheckoutView` COD shipment creation on `ProductServiceClient.confirm_stock()`.

### Task 66: Fix `payment-service` KHQR Validation & `user-service` Registration Name Persistence (`QA-BUG-007`, `QA-BUG-008`)
- **Modify:** `backend/services/payment-service/apps/payments/views.py`, `backend/services/user-service/apps/accounts/serializers.py`
- **Test:** `backend/services/payment-service/tests/test_payment_service.py`, `backend/services/user-service/tests/test_user_service.py`
- Return `400` on invalid/non-positive `KHQRGenerateView` amounts; persist `first_name` and `last_name` in `UserRegistrationSerializer`.

### Task 67: Fix CI Typecheck, Admin Dispatch, Verification Scripts, `py-common` & Dockerfiles (`QA-BUG-009`, `011`, `012`, `013`, `016`)
- **Modify:** `apps/web/package.json`, `apps/admin/package.json`, `apps/admin/app/dispatch/page.tsx`, `test_live_gateway.py`, `scripts/verify_e2e_pipeline.py`, `scripts/verify_delivery_pipeline.py`, `packages/py-common/py_common/{permissions.py,auth.py}`, `packages/py-common/tests/test_py_common.py`, `backend/services/*/Dockerfile`

### Task 68: Full Re-Verification (Gates 1–4), QA Report Update & Git Commit
- Re-run all static, unit, integration, Docker Compose, adversarial, and browser checks; update `docs/plans/2026-12-02-qa-qc-report.md` and `docs/plans/task.md`; commit changes cleanly on `qa/full-system-audit`.
