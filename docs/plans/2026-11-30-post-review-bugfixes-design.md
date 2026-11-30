# Post-Review Bug Fixes & Security Hardening Design

**Date**: 2026-11-30  
**Status**: Approved  
**Author**: Antigravity Assistant & Engineering Team  
**Scope**: Option 1 Hardening Follow-up (5 Findings from `/find-bugs`)

---

## 1. Context & Motivation

Following the initial merge-readiness review of `feat/backend-devops-hardening`, a rigorous security and code audit (`/find-bugs`) identified 5 distinct issues across 4 Django microservices:
1. **Broken Authorization & Timing Side-Channel in `OrderDetailDeliveryView`** (`order-service`): Null tokens evaluate `None != None` -> `False`, granting access; non-constant time comparison `!=`; staff/internal callers blocked.
2. **Deactivated Account Bypass** (`user-service`): `GoogleAuthView` and `RefreshTokenSerializer` fail to validate `user.is_active`, allowing disabled/suspended accounts to log in or refresh tokens.
3. **Cancelled Order Payment Creation & Ghost Shipment** (`payment-service` & `order-service`): `PaymentCreateView` allows payment intents for `CANCELLED` orders; `InternalOrderStatusUpdateView` revives `CANCELLED` orders to `PROCESSING`/`PAID` and ignores failed `ProductServiceClient.confirm_stock()` responses.
4. **Guest Notification Information Disclosure** (`notification-service`): Non-privileged tokens lacking `user_id` execute `filter(user_id=None)` and leak guest customer notifications.
5. **Payment Existence Enumeration** (`payment-service`): `PaymentOrderByUUIDView` returns `404` prior to `_authorize_payment_order()`, leaking whether an order has a payment.

---

## 2. Approach 1 Design Specifications

### 2.1 User Service (`user-service`)
- **`apps/accounts/views.py` (`GoogleAuthView`)**:
  - After retrieving `user = User.objects.filter(email=email).first()`:
    - If `user` exists and `not user.is_active`:
      - Return HTTP `403 FORBIDDEN` with `{"error": "Account is disabled."}`.
- **`apps/accounts/serializers.py` (`RefreshTokenSerializer`)**:
  - In `validate(self, attrs)`:
    - After `user = User.objects.get(id=user_id)`:
      - If `not user.is_active`:
        - Raise `serializers.ValidationError({"error": "Account is disabled."})`.

### 2.2 Order Service (`order-service`)
- **`apps/orders/views.py` (`is_order_authorized`)**:
  - Create a centralized authorization helper `_is_order_authorized(request, order)`:
    1. Returns `True` if `has_valid_internal_key(request)`.
    2. Returns `True` if `request.user.is_authenticated` and (`request.user.is_staff` or `request.user.is_superuser`) or `IsAdminOrStaffUser().has_permission(request, None)`.
    3. Returns `True` if `user_id = get_current_user_id(request)` and `order.user_id == user_id`.
    4. Returns `True` if `order.guest_access_token` is non-empty and `hmac.compare_digest(token, order.guest_access_token)`.
    5. Returns `False` otherwise.
- **`OrderDetailDeliveryView`**:
  - Replace the faulty inline check with `if not _is_order_authorized(request, order): return Response(..., status=403)`.
- **`InternalOrderStatusUpdateView`**:
  - If `order.status == 'CANCELLED'`:
    - Return HTTP `400 BAD_REQUEST` (`{"error": {"code": "ORDER_ALREADY_CANCELLED", "message": "Cannot update status of a cancelled order."}}`).
  - When confirming stock on `payment_status == 'PAID'`:
    - If `order.stock_reservation_id`:
      - Check if `ProductServiceClient.confirm_stock(str(order.stock_reservation_id))` succeeds.
      - If it returns `False`, abort state transition and return HTTP `502 BAD_GATEWAY` or `400 BAD_REQUEST` (`STOCK_CONFIRM_FAILED`), preventing shipment creation.
- **`AdminOrderStatusUpdateView`**:
  - Apply the same protection preventing transition from `CANCELLED` to `PAID` without valid stock confirmation.

### 2.3 Payment Service (`payment-service`)
- **`apps/payments/views.py` (`PaymentCreateView`)**:
  - In `post(self, request)`:
    - Inspect `order_summary.get('status')`.
    - If `order_status in ('CANCELLED', 'DELIVERED', 'REFUNDED')`:
      - Return HTTP `400 BAD_REQUEST` (`{"error": {"code": "INVALID_ORDER_STATUS", "message": f"Cannot initiate payment for order with status '{order_status}'."}}`).
- **`apps/payments/views.py` (`PaymentOrderByUUIDView`)**:
  - In `get(self, request, order_id)`:
    - Invoke `_authorize_payment_order(request, str(order_id))` *before* querying `Payment.objects.filter(order_id=order_id)`.
    - If unauthorized, caller receives HTTP `403 FORBIDDEN` regardless of whether a payment record exists.

### 2.4 Notification Service (`notification-service`)
- **`apps/notifications/views.py` (`_scoped_notification_queryset`)**:
  - In non-privileged branch:
    - Extract `token_user_id = payload.get('user_id')`.
    - If not `token_user_id`:
      - Return `Notification.objects.none()`.
    - Else:
      - Filter `qs = qs.filter(user_id=token_user_id)`.

---

## 3. Verification & Testing Plan
- Write targeted pytest cases for each microservice using TDD (test red -> test green).
- Execute `python -B scripts/run_all_tests.py` ensuring 100% pass rate.
- Run frontend test suite (`pnpm test`) and typecheck (`pnpm typecheck`).
- Validate static lint rules (`ruff.toml` / AST scan).
- Commit changes and push to `feat/backend-devops-hardening` to trigger GitHub Actions on PR #19.
