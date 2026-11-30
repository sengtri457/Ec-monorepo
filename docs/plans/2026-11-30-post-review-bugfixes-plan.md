# Implementation Plan: Post-Review Bug Fixes & Security Hardening

- **Parent Plan**: [2026-11-29-backend-devops-hardening.md](file:///D:/Sv23/EC/docs/plans/2026-11-29-backend-devops-hardening.md)
- **Design Spec**: [2026-11-30-post-review-bugfixes-design.md](file:///D:/Sv23/EC/docs/plans/2026-11-30-post-review-bugfixes-design.md)
- **Branch**: `feat/backend-devops-hardening`
- **PR**: [#19](https://github.com/sengtri457/Ec-monorepo/pull/19)

---

## Task Breakdown

### Task 44: Fix user-service Inactive Account Bypass (Google OAuth & Token Refresh)
- **Goal**: Prevent disabled/suspended user accounts from authenticating via Google OAuth or refreshing JWT tokens.
- **Files**:
  - `backend/services/user-service/apps/accounts/views.py`
  - `backend/services/user-service/apps/accounts/serializers.py`
  - `backend/services/user-service/tests/test_user_service.py`
- **Actions**:
  1. Add tests in `test_user_service.py`: `test_google_auth_rejects_inactive_account` and `test_refresh_token_rejects_inactive_account`.
  2. In `GoogleAuthView`: check `if user and not user.is_active: return Response({"error": "Account is disabled."}, status=403)`.
  3. In `RefreshTokenSerializer.validate`: check `if not user.is_active: raise serializers.ValidationError("Account is disabled.")`.
  4. Verify with pytest.

### Task 45: Fix order-service Delivery Auth, Timing Side-Channel & Cancelled Order Sync
- **Goal**: Harden `OrderDetailDeliveryView` against null token bypass, timing attacks, and staff lockout; prevent reviving cancelled orders or creating ghost shipments on stock confirm failures.
- **Files**:
  - `backend/services/order-service/apps/orders/views.py`
  - `backend/services/order-service/tests/test_order_service.py`
  - `backend/services/order-service/apps/orders/tests/test_delivery_api.py`
- **Actions**:
  1. Add tests:
     - `test_order_delivery_blocks_null_token_when_order_token_is_none`
     - `test_order_delivery_allows_staff_user`
     - `test_internal_status_update_rejects_update_on_cancelled_order`
     - `test_internal_status_update_fails_when_stock_confirm_fails`
  2. Implement `_is_order_authorized` helper using `hmac.compare_digest` with truthy token checks and staff/internal permissions.
  3. Update `OrderDetailDeliveryView` to use `_is_order_authorized`.
  4. In `InternalOrderStatusUpdateView`:
     - Reject updates if `order.status == 'CANCELLED'`.
     - In `payment_status == 'PAID'` block, verify `ProductServiceClient.confirm_stock()` returns `True` before creating shipment.
  5. In `AdminOrderStatusUpdateView`: prevent transitioning `CANCELLED` order to `PAID` without valid stock confirmation.

### Task 46: Fix payment-service Cancelled Order Check & 404 Timing Order
- **Goal**: Prevent initiating payments for cancelled orders; prevent order payment existence enumeration in `PaymentOrderByUUIDView`.
- **Files**:
  - `backend/services/payment-service/apps/payments/views.py`
  - `backend/services/payment-service/tests/test_payment_service.py`
- **Actions**:
  1. Add tests:
     - `test_create_payment_rejects_cancelled_order`
     - `test_payment_order_by_uuid_authorizes_before_404`
  2. In `PaymentCreateView`: check `if (order_summary.get('status') or '').upper() in ('CANCELLED', 'DELIVERED', 'REFUNDED'): return Response(..., status=400)`.
  3. In `PaymentOrderByUUIDView`: run `_authorize_payment_order(request, str(order_id))` before querying database for payment record.

### Task 47: Fix notification-service Guest Notification Leak on Missing user_id
- **Goal**: Prevent JWT tokens lacking `user_id` claim from retrieving guest customer notifications.
- **Files**:
  - `backend/services/notification-service/apps/notifications/views.py`
  - `backend/services/notification-service/tests/test_notification_service.py`
- **Actions**:
  1. Add test: `test_notification_list_empty_when_token_lacks_user_id`.
  2. In `_scoped_notification_queryset`: if `not is_privileged` and `not payload.get('user_id')`, return `Notification.objects.none()`.

### Task 48: Full Verification Suite, Changelog Update & Remote Push
- **Goal**: Run complete multi-service regression suite, update documentation, and push to origin to trigger GitHub Actions on PR #19.
- **Actions**:
  1. Run `python -B scripts/run_all_tests.py` across all 5 services.
  2. Run reference backend tests `pytest -v -p no:cacheprovider`.
  3. Run frontend monorepo checks (`typecheck`, `lint`, `test`).
  4. Update `CHANGELOG.md` with post-review security fixes.
  5. Commit and push to `origin feat/backend-devops-hardening`.
  6. Check PR #19 GitHub Actions status.
