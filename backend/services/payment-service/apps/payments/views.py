import datetime
import hmac
import logging
import os
import time
from decimal import Decimal, InvalidOperation
import jwt
from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.core.permissions import IsInternalService, has_valid_internal_key
from apps.payments.client import OrderServiceClient, OrderServiceUnavailableError
from apps.payments.khqr import generate_khqr_md5, generate_khqr_payload
from apps.payments.models import Payment, PaymentTransaction
from apps.payments.providers import BakongOpenAPIProvider, BakongProviderError
from apps.payments.serializers import CreatePaymentSerializer, PaymentDetailSerializer

logger = logging.getLogger(__name__)


def _decode_jwt_payload(request) -> dict | None:
    auth_header = request.headers.get('Authorization', '')
    if not auth_header:
        return None
    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != 'bearer':
        return None
    secret = os.environ.get('JWT_SECRET_KEY') or getattr(settings, 'JWT_SECRET_KEY', settings.SECRET_KEY)
    if not secret:
        return None
    try:
        payload = jwt.decode(parts[1], secret, algorithms=['HS256'])
    except jwt.PyJWTError:
        return None
    if payload.get('token_type') != 'access':
        return None
    return payload


def _is_staff_or_internal(request) -> bool:
    if has_valid_internal_key(request):
        return True
    payload = _decode_jwt_payload(request)
    return bool(payload and (payload.get('is_staff') or payload.get('is_superuser')))


def _matches_order_summary(request, order_summary: dict) -> bool:
    if _is_staff_or_internal(request):
        return True
    order_token = request.headers.get('X-Order-Token') or request.query_params.get('token') or ''
    expected_token = order_summary.get('guest_access_token') or ''
    if expected_token and order_token and hmac.compare_digest(order_token, expected_token):
        return True
    payload = _decode_jwt_payload(request)
    if payload and order_summary.get('user_id') is not None:
        return payload.get('user_id') == order_summary.get('user_id')
    return False


def _authorize_payment_order(request, order_id: str) -> dict | None:
    if _is_staff_or_internal(request):
        return None
    try:
        order_summary = OrderServiceClient.get_order_summary(order_id)
    except OrderServiceUnavailableError:
        return {"_unavailable": True}
    if not order_summary or not _matches_order_summary(request, order_summary):
        raise PermissionDenied("Valid order authorization is required.")
    return order_summary


def _khqr_expiration_minutes() -> int:
    return int(os.environ.get('KHQR_EXPIRATION_MINUTES') or getattr(settings, 'KHQR_EXPIRATION_MINUTES', 15))


def _bakong_poll_cooldown_seconds() -> int:
    return int(os.environ.get('BAKONG_POLL_COOLDOWN_SECONDS') or getattr(settings, 'BAKONG_POLL_COOLDOWN_SECONDS', 3))


def _assign_fresh_khqr(payment: Payment, bill_number: str) -> None:
    bakong_account = getattr(settings, 'BAKONG_ACCOUNT_ID', 'clothes@abaa')
    merchant_name = getattr(settings, 'BAKONG_MERCHANT_NAME', 'Clothes Apparel Co')
    merchant_city = getattr(settings, 'BAKONG_MERCHANT_CITY', 'Phnom Penh')
    phone_number = getattr(settings, 'BAKONG_PHONE_NUMBER', '')
    ttl_minutes = _khqr_expiration_minutes()

    now_ms = int(time.time() * 1000)
    payload = generate_khqr_payload(
        bakong_account_id=bakong_account,
        merchant_name=merchant_name,
        merchant_city=merchant_city,
        amount=payment.amount_usd,
        currency='USD',
        bill_number=bill_number,
        store_label=merchant_name,
        phone_number=phone_number,
        expiration_minutes=ttl_minutes,
        timestamp_ms=now_ms,
    )
    md5_hash = generate_khqr_md5(payload)
    # Advance timestamp by 1ms if refreshed within the same millisecond so MD5 always rotates.
    if md5_hash == payment.khqr_md5:
        payload = generate_khqr_payload(
            bakong_account_id=bakong_account,
            merchant_name=merchant_name,
            merchant_city=merchant_city,
            amount=payment.amount_usd,
            currency='USD',
            bill_number=bill_number,
            store_label=merchant_name,
            phone_number=phone_number,
            expiration_minutes=ttl_minutes,
            timestamp_ms=now_ms + 1,
        )
        md5_hash = generate_khqr_md5(payload)

    payment.khqr_payload = payload
    payment.khqr_md5 = md5_hash
    payment.transaction_reference = md5_hash
    payment.status = 'PENDING'
    payment.expires_at = timezone.now() + datetime.timedelta(minutes=ttl_minutes)
    payment.last_checked_at = None
    payment.save(update_fields=[
        'khqr_payload',
        'khqr_md5',
        'transaction_reference',
        'status',
        'expires_at',
        'last_checked_at',
    ])


def _demo_verification_enabled() -> bool:
    env_demo = os.environ.get('ALLOW_DEMO_PAYMENT_VERIFICATION')
    if env_demo is not None:
        return env_demo.lower() in ('true', '1', 'yes')
    return bool(settings.DEBUG)


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        db_status = "healthy"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception as exc:
            logger.exception("Payment service health check database error")
            db_status = f"unhealthy: {exc}" if settings.DEBUG else "unhealthy"

        return Response({
            "service": "payment-service",
            "status": "healthy" if db_status == "healthy" else "degraded",
            "database": db_status,
            "bakong_token": BakongOpenAPIProvider.inspect_token_status()["status"],
            "timestamp": timezone.now().isoformat()
        }, status=status.HTTP_200_OK if db_status == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE)


class PaymentCreateView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = CreatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        order_id = data['order_id']
        payment_method = data['payment_method']

        try:
            order_summary = OrderServiceClient.get_order_summary(str(order_id))
        except OrderServiceUnavailableError:
            return Response(
                {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to validate order with order-service."}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if not order_summary:
            return Response(
                {"error": {"code": "ORDER_NOT_FOUND", "message": "Order not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not _matches_order_summary(request, order_summary):
            raise PermissionDenied("Valid order authorization is required to initiate payment.")

        order_status = (order_summary.get('status') or '').upper()
        if order_status in ('CANCELLED', 'DELIVERED', 'REFUNDED'):
            return Response(
                {"error": {"code": "INVALID_ORDER_STATUS", "message": f"Cannot initiate payment for order with status '{order_status}'."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if order_summary.get('payment_status') == 'PAID':
            return Response(
                {"error": {"code": "ALREADY_PAID", "message": "Order is already paid."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        authoritative_usd = Decimal(str(order_summary['total_usd']))
        if abs(data['amount_usd'] - authoritative_usd) > Decimal('0.01'):
            return Response(
                {"error": {"code": "AMOUNT_MISMATCH", "message": "Payment amount does not match authoritative order total."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order_number = order_summary.get('order_number') or data.get('order_number', '')
        amount_khr = order_summary.get('total_khr') or data.get('amount_khr', 0)

        existing_open_preview = Payment.objects.filter(
            order_id=order_id,
            status__in=('PENDING', 'EXPIRED'),
        ).first()
        if existing_open_preview and existing_open_preview.payment_method == 'KHQR':
            preview_expired = existing_open_preview.status == 'EXPIRED' or (
                existing_open_preview.expires_at is not None
                and timezone.now() >= existing_open_preview.expires_at
            )
            if preview_expired:
                try:
                    extended, reason = OrderServiceClient.extend_order_reservation(
                        str(order_id),
                        ttl_minutes=_khqr_expiration_minutes(),
                    )
                except OrderServiceUnavailableError:
                    return Response(
                        {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to extend stock reservation with order-service."}},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
                if not extended:
                    err_status = status.HTTP_409_CONFLICT if reason == "STOCK_UNAVAILABLE" else status.HTTP_400_BAD_REQUEST
                    return Response(
                        {"error": {"code": reason or "STOCK_UNAVAILABLE", "message": "Reserved stock is no longer available for this order."}},
                        status=err_status,
                    )

        with transaction.atomic():
            completed_payment = Payment.objects.filter(
                order_id=order_id,
                status='COMPLETED'
            ).first()
            if completed_payment:
                return Response(
                    {"error": {"code": "ALREADY_PAID", "message": "Order is already paid."}},
                    status=status.HTTP_400_BAD_REQUEST
                )

            existing_open = Payment.objects.filter(
                order_id=order_id,
                status__in=('PENDING', 'EXPIRED'),
            ).first()
            if existing_open:
                is_expired = existing_open.status == 'EXPIRED' or (
                    existing_open.expires_at is not None and timezone.now() >= existing_open.expires_at
                )
                if existing_open.payment_method == 'KHQR' and is_expired:
                    _assign_fresh_khqr(existing_open, existing_open.order_number or str(order_id)[:8])
                return Response(PaymentDetailSerializer(existing_open).data, status=status.HTTP_200_OK)

            payment = Payment.objects.create(
                order_id=order_id,
                order_number=order_number,
                payment_method=payment_method,
                amount_usd=authoritative_usd,
                amount_khr=amount_khr,
                status='PENDING'
            )

            if payment_method == 'KHQR':
                _assign_fresh_khqr(payment, order_number or str(order_id)[:8])

            PaymentTransaction.objects.create(
                payment=payment,
                action='PAYMENT_CREATED',
                raw_data={'method': payment_method, 'amount_usd': str(authoritative_usd)}
            )

        return Response(PaymentDetailSerializer(payment).data, status=status.HTTP_201_CREATED)


class PaymentDetailView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, id):
        payment = Payment.objects.filter(id=id).first()
        if not payment:
            return Response({"error": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)
        auth_state = _authorize_payment_order(request, str(payment.order_id))
        if isinstance(auth_state, dict) and auth_state.get("_unavailable"):
            return Response(
                {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to verify order ownership."}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(PaymentDetailSerializer(payment).data, status=status.HTTP_200_OK)


def _check_and_settle_bakong(
    payment: Payment,
    *,
    force: bool = False,
    action_name: str = 'BAKONG_OPENAPI_VERIFIED',
) -> tuple[Payment, str, str]:
    """Query NBC Bakong OpenAPI for payment status and atomically settle if paid."""
    if not BakongOpenAPIProvider.is_configured():
        return payment, "demo_mode", ""
    if not payment.khqr_md5:
        return payment, "ok", ""

    now = timezone.now()
    cooldown = datetime.timedelta(seconds=_bakong_poll_cooldown_seconds())
    if not force and payment.last_checked_at is not None and (now - payment.last_checked_at) < cooldown:
        return payment, "ok", ""

    payment.last_checked_at = now
    payment.save(update_fields=['last_checked_at'])
    try:
        check_result = BakongOpenAPIProvider.check_transaction_by_md5(
            payment.khqr_md5,
            expected_amount=payment.amount_usd,
            expected_currency='USD',
            expected_account_id=getattr(settings, 'BAKONG_ACCOUNT_ID', ''),
        )
    except BakongProviderError as exc:
        logger.warning("Bakong status poll failed for payment %s [%s]: %s", payment.id, exc.code, exc)
        if exc.code == "BAKONG_AUTH_ERROR":
            return (
                payment,
                "provider_auth_error",
                "Automatic Bakong verification authentication failed. Click 'Check Payment Status' or contact support with your order reference.",
            )
        if exc.code == "BAKONG_RATE_LIMITED":
            return (
                payment,
                "provider_rate_limited",
                "NBC Bakong API daily request limit reached. Automatic checks are paused — click 'Check Payment Status' to retry manually or contact support.",
            )
        return (
            payment,
            "provider_unavailable",
            "Unable to reach NBC Bakong verification right now. Automatic checks will keep retrying.",
        )

    if check_result.paid:
        settled, _, sync_error = _complete_payment_and_notify(
            payment.id,
            action_name,
            check_result.raw_response or {'md5': payment.khqr_md5},
            provider_reference=check_result.provider_reference,
            allow_re_reserve=force,
        )
        if sync_error or not settled:
            return (
                payment,
                "order_sync_error",
                "Payment was received by Bakong, but order synchronization failed. Retrying automatically.",
            )
        return settled, "ok", ""

    return payment, "ok", ""


class PaymentStatusView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, id):
        payment = Payment.objects.filter(id=id).first()
        if not payment:
            return Response({"error": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)
        auth_state = _authorize_payment_order(request, str(payment.order_id))
        if isinstance(auth_state, dict) and auth_state.get("_unavailable"):
            return Response(
                {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to verify order ownership."}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        verification_state = "ok" if BakongOpenAPIProvider.is_configured() else "demo_mode"
        verification_message = ""

        if payment.status == 'PENDING' and payment.payment_method == 'KHQR':
            now = timezone.now()
            if payment.expires_at and now >= payment.expires_at:
                if payment.khqr_md5 and BakongOpenAPIProvider.is_configured():
                    payment, verification_state, verification_message = _check_and_settle_bakong(
                        payment,
                        force=True,
                    )
                if payment.status != 'COMPLETED':
                    payment.status = 'EXPIRED'
                    payment.save(update_fields=['status'])
            else:
                payment, verification_state, verification_message = _check_and_settle_bakong(
                    payment,
                    force=False,
                )

        return Response(
            {
                **PaymentDetailSerializer(payment).data,
                "verification_state": verification_state,
                "verification_message": verification_message,
            },
            status=status.HTTP_200_OK,
        )


class PaymentRefreshView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, id):
        payment = Payment.objects.filter(id=id).first()
        if not payment:
            return Response({"error": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)
        auth_state = _authorize_payment_order(request, str(payment.order_id))
        if isinstance(auth_state, dict) and auth_state.get("_unavailable"):
            return Response(
                {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to verify order ownership."}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if payment.payment_method != 'KHQR':
            return Response(
                {"error": {"code": "INVALID_PAYMENT_METHOD", "message": "Only KHQR payments can be refreshed."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if payment.status in ('COMPLETED', 'REFUNDED'):
            return Response(
                {"error": {"code": "ALREADY_SETTLED", "message": "Settled payments cannot be refreshed."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order_summary = auth_state if isinstance(auth_state, dict) else None
        if order_summary is None:
            try:
                order_summary = OrderServiceClient.get_order_summary(str(payment.order_id))
            except OrderServiceUnavailableError:
                return Response(
                    {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to validate order with order-service."}},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
        if order_summary:
            order_status = (order_summary.get('status') or '').upper()
            if order_status in ('CANCELLED', 'DELIVERED', 'REFUNDED') or order_summary.get('payment_status') == 'PAID':
                return Response(
                    {"error": {"code": "ORDER_NOT_PAYABLE", "message": "Order is no longer eligible for KHQR payment."}},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            extended, reason = OrderServiceClient.extend_order_reservation(
                str(payment.order_id),
                ttl_minutes=_khqr_expiration_minutes(),
            )
        except OrderServiceUnavailableError:
            return Response(
                {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to extend stock reservation with order-service."}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if not extended:
            err_status = status.HTTP_409_CONFLICT if reason == "STOCK_UNAVAILABLE" else status.HTTP_400_BAD_REQUEST
            return Response(
                {"error": {"code": reason or "STOCK_UNAVAILABLE", "message": "Reserved stock is no longer available for this order."}},
                status=err_status,
            )

        with transaction.atomic():
            locked = Payment.objects.select_for_update().get(id=payment.id)
            if locked.status in ('COMPLETED', 'REFUNDED'):
                return Response(
                    {"error": {"code": "ALREADY_SETTLED", "message": "Settled payments cannot be refreshed."}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            _assign_fresh_khqr(locked, locked.order_number or str(locked.order_id)[:8])
            PaymentTransaction.objects.create(
                payment=locked,
                action='KHQR_REFRESHED',
                raw_data={'md5': locked.khqr_md5, 'expires_at': locked.expires_at.isoformat() if locked.expires_at else None},
            )

        return Response(PaymentDetailSerializer(locked).data, status=status.HTTP_200_OK)


class PaymentOrderByUUIDView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, order_id):
        auth_state = _authorize_payment_order(request, str(order_id))
        if isinstance(auth_state, dict) and auth_state.get("_unavailable"):
            return Response(
                {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to verify order ownership."}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        payment = Payment.objects.filter(order_id=order_id).first()
        if not payment:
            return Response({"error": "Payment for specified order not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(PaymentDetailSerializer(payment).data, status=status.HTTP_200_OK)


def _complete_payment_and_notify(
    payment_id,
    action_name: str,
    raw_data: dict,
    provider_reference: str = '',
    allow_re_reserve: bool = False,
) -> tuple[Payment | None, bool, str | None]:
    """
    Atomically lock and mark a payment COMPLETED, then notify order-service.
    Returns (payment, was_already_completed, error_message). Rolls back on sync failure.
    """
    synced = False
    re_reserve_reason = ""
    payment = None

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(id=payment_id)
        if payment.status == 'COMPLETED':
            return payment, True, None

        payment.status = 'COMPLETED'
        payment.paid_at = timezone.now()
        update_fields = ['status', 'paid_at']
        if provider_reference:
            payment.provider_reference = provider_reference[:150]
            update_fields.append('provider_reference')
        payment.save(update_fields=update_fields)

        PaymentTransaction.objects.create(
            payment=payment,
            action=action_name,
            raw_data=raw_data,
        )

        synced = OrderServiceClient.notify_order_paid(
            order_id=str(payment.order_id),
            payment_id=str(payment.id),
        )
        if not synced and allow_re_reserve:
            try:
                extended, re_reserve_reason = OrderServiceClient.extend_order_reservation(
                    str(payment.order_id),
                    ttl_minutes=_khqr_expiration_minutes(),
                )
            except OrderServiceUnavailableError:
                extended = False
                re_reserve_reason = "ORDER_SERVICE_UNAVAILABLE"

            if extended:
                re_reserve_reason = ""
                synced = OrderServiceClient.notify_order_paid(
                    order_id=str(payment.order_id),
                    payment_id=str(payment.id),
                )

        if not synced:
            transaction.set_rollback(True)

    if not synced:
        if re_reserve_reason == "STOCK_UNAVAILABLE":
            if not PaymentTransaction.objects.filter(
                payment_id=payment_id,
                action='BAKONG_PAID_STOCK_UNAVAILABLE',
            ).exists():
                PaymentTransaction.objects.create(
                    payment_id=payment_id,
                    action='BAKONG_PAID_STOCK_UNAVAILABLE',
                    raw_data=raw_data,
                )
        err_msg = (
            f"Order service synchronization failed ({re_reserve_reason})."
            if re_reserve_reason
            else "Order service synchronization failed."
        )
        return None, False, err_msg

    return payment, False, None


class PaymentVerifyView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, id):
        payment_lookup = Payment.objects.filter(id=id).first()
        if not payment_lookup:
            return Response({"error": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)

        is_internal = has_valid_internal_key(request)
        action_name = 'VERIFIED_SUCCESSFUL' if is_internal else 'SIMULATED_DEMO_VERIFIED'
        raw_payload = request.data or {'status': 'COMPLETED', 'mode': action_name}
        provider_ref = ''
        live_bakong = False
        was_expired = False

        if not is_internal:
            live_bakong = payment_lookup.payment_method == 'KHQR' and BakongOpenAPIProvider.is_configured()
            if live_bakong:
                auth_state = _authorize_payment_order(request, str(payment_lookup.order_id))
                if isinstance(auth_state, dict) and auth_state.get("_unavailable"):
                    return Response(
                        {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to verify order ownership."}},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
                was_expired = payment_lookup.status == 'EXPIRED' or (
                    payment_lookup.status == 'PENDING'
                    and payment_lookup.expires_at is not None
                    and timezone.now() >= payment_lookup.expires_at
                )
                if payment_lookup.status != 'COMPLETED':
                    if not payment_lookup.khqr_md5:
                        if was_expired:
                            payment_lookup.status = 'EXPIRED'
                            payment_lookup.save(update_fields=['status'])
                            return Response(
                                {"error": {"code": "PAYMENT_EXPIRED", "message": "KHQR payment session expired. Refresh QR to continue."}},
                                status=status.HTTP_400_BAD_REQUEST,
                            )
                        return Response(
                            {"error": {"code": "PAYMENT_NOT_YET_RECEIVED", "message": "Payment has not been received by Bakong yet."}},
                            status=status.HTTP_402_PAYMENT_REQUIRED,
                        )
                    try:
                        check_result = BakongOpenAPIProvider.check_transaction_by_md5(
                            payment_lookup.khqr_md5,
                            expected_amount=payment_lookup.amount_usd,
                            expected_currency='USD',
                            expected_account_id=getattr(settings, 'BAKONG_ACCOUNT_ID', ''),
                        )
                    except BakongProviderError as exc:
                        logger.warning("Bakong manual verify failed for payment %s [%s]: %s", payment_lookup.id, exc.code, exc)
                        if exc.code == "BAKONG_AUTH_ERROR":
                            err_msg = "Bakong API authentication failed. Please verify BAKONG_API_TOKEN."
                        elif exc.code == "BAKONG_RATE_LIMITED":
                            err_msg = "NBC Bakong API rate limit exceeded. Please try again later."
                        else:
                            err_msg = "Unable to verify transaction with NBC Bakong."
                        return Response(
                            {"error": {"code": exc.code, "message": err_msg}},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE,
                        )
                    if not check_result.paid:
                        if was_expired:
                            payment_lookup.status = 'EXPIRED'
                            payment_lookup.save(update_fields=['status'])
                            return Response(
                                {"error": {"code": "PAYMENT_EXPIRED", "message": "KHQR payment session expired. Refresh QR to continue."}},
                                status=status.HTTP_400_BAD_REQUEST,
                            )
                        return Response(
                            {"error": {"code": "PAYMENT_NOT_YET_RECEIVED", "message": "Payment has not been received by Bakong yet."}},
                            status=status.HTTP_402_PAYMENT_REQUIRED,
                        )
                    if was_expired:
                        order_summary = auth_state if isinstance(auth_state, dict) else None
                        if order_summary is None:
                            try:
                                order_summary = OrderServiceClient.get_order_summary(str(payment_lookup.order_id))
                            except OrderServiceUnavailableError:
                                return Response(
                                    {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to validate order status before settling expired KHQR."}},
                                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                                )
                        if order_summary and (order_summary.get('status') or '').upper() == 'CANCELLED':
                            if not payment_lookup.transactions.filter(action='BAKONG_PAID_AFTER_CANCEL').exists():
                                PaymentTransaction.objects.create(
                                    payment=payment_lookup,
                                    action='BAKONG_PAID_AFTER_CANCEL',
                                    raw_data=check_result.raw_response or {'md5': payment_lookup.khqr_md5},
                                )
                            return Response(
                                {"error": {"code": "ORDER_CANCELLED_BUT_PAID", "message": "Payment was received by Bakong after the order was cancelled. Manual refund or resolution is required."}},
                                status=status.HTTP_409_CONFLICT,
                            )
                    action_name = 'BAKONG_OPENAPI_VERIFIED'
                    raw_payload = check_result.raw_response or {'md5': payment_lookup.khqr_md5}
                    provider_ref = check_result.provider_reference
            else:
                if not _demo_verification_enabled():
                    return Response({
                        "error": {
                            "code": "FORBIDDEN",
                            "message": "Direct public payment verification is disabled without internal authorization."
                        }
                    }, status=status.HTTP_403_FORBIDDEN)
                auth_state = _authorize_payment_order(request, str(payment_lookup.order_id))
                if isinstance(auth_state, dict) and auth_state.get("_unavailable"):
                    return Response(
                        {"error": {"code": "ORDER_SERVICE_UNAVAILABLE", "message": "Unable to verify order ownership."}},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
                if payment_lookup.status == 'EXPIRED' or (
                    payment_lookup.status == 'PENDING'
                    and payment_lookup.expires_at
                    and timezone.now() >= payment_lookup.expires_at
                ):
                    payment_lookup.status = 'EXPIRED'
                    payment_lookup.save(update_fields=['status'])
                    return Response(
                        {"error": {"code": "PAYMENT_EXPIRED", "message": "KHQR payment session expired. Refresh QR to continue."}},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        payment, already_completed, sync_error = _complete_payment_and_notify(
            id,
            action_name,
            raw_payload,
            provider_reference=provider_ref,
            allow_re_reserve=bool(not is_internal and live_bakong and was_expired),
        )
        if sync_error:
            return Response(
                {"error": {"code": "ORDER_SYNC_FAILED", "message": "Payment verification aborted because order-service synchronization failed."}},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        if already_completed:
            return Response({
                'status': 'SUCCESS',
                'payment': PaymentDetailSerializer(payment).data,
                'message': 'Payment already verified and completed.'
            }, status=status.HTTP_200_OK)

        return Response({
            'status': 'SUCCESS',
            'payment': PaymentDetailSerializer(payment).data,
            'message': 'Payment verified and Order Service notified.'
        }, status=status.HTTP_200_OK)


class PaymentCallbackView(APIView):
    permission_classes = [IsInternalService]

    def post(self, request):
        md5_hash = request.data.get('md5') or request.data.get('khqr_md5') or request.data.get('transaction_reference')
        if not md5_hash:
            return Response({"error": "Missing md5 or transaction_reference in callback."}, status=status.HTTP_400_BAD_REQUEST)

        payment_lookup = (
            Payment.objects.filter(transaction_reference=md5_hash).first()
            or Payment.objects.filter(khqr_md5=md5_hash).first()
        )
        if not payment_lookup:
            return Response({"error": "No matching payment record found."}, status=status.HTTP_404_NOT_FOUND)

        _, already_completed, sync_error = _complete_payment_and_notify(
            payment_lookup.id,
            'CALLBACK_VERIFIED',
            request.data,
        )
        if sync_error:
            return Response(
                {"error": {"code": "ORDER_SYNC_FAILED", "message": "Order service synchronization failed."}},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        if already_completed:
            return Response({"status": "SUCCESS", "message": "Callback already processed (idempotent)."}, status=status.HTTP_200_OK)

        return Response({"status": "SUCCESS", "message": "Callback processed."}, status=status.HTTP_200_OK)


class KHQRGenerateView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        amount = request.data.get('amount')
        currency = request.data.get('currency', 'USD').upper()
        bill_number = request.data.get('bill_number', 'TEST-BILL')

        if amount is None or str(amount).strip() == '':
            return Response({'error': 'Amount is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            parsed_amount = Decimal(str(amount))
        except (InvalidOperation, ValueError, TypeError):
            return Response({'error': 'Invalid amount format.'}, status=status.HTTP_400_BAD_REQUEST)

        if not parsed_amount.is_finite() or parsed_amount <= 0:
            return Response({'error': 'Amount must be greater than zero.'}, status=status.HTTP_400_BAD_REQUEST)

        if currency not in ('USD', 'KHR'):
            return Response({'error': 'Unsupported currency. Use USD or KHR.'}, status=status.HTTP_400_BAD_REQUEST)

        bakong_account = getattr(settings, 'BAKONG_ACCOUNT_ID', 'clothes@abaa')
        merchant_name = getattr(settings, 'BAKONG_MERCHANT_NAME', 'Clothes Apparel Co')
        merchant_city = getattr(settings, 'BAKONG_MERCHANT_CITY', 'Phnom Penh')

        payload = generate_khqr_payload(
            bakong_account_id=bakong_account,
            merchant_name=merchant_name,
            merchant_city=merchant_city,
            amount=parsed_amount,
            currency=currency,
            bill_number=bill_number,
            store_label=merchant_name
        )
        md5_hash = generate_khqr_md5(payload)

        return Response({
            'qr_payload': payload,
            'md5': md5_hash,
            'bakong_account': bakong_account,
            'currency': currency,
            'amount': str(amount),
        }, status=status.HTTP_200_OK)


class InternalOrderPaymentRefundView(APIView):
    permission_classes = [IsInternalService]

    def post(self, request, order_id):
        reason_ref = str((request.data or {}).get('reason', '')).strip()[:120]
        now = timezone.now()

        with transaction.atomic():
            payments = list(
                Payment.objects.select_for_update()
                .filter(order_id=order_id)
                .order_by('-created_at')
            )
            if not payments:
                return Response(
                    {"error": {"code": "NOT_FOUND", "message": "Payment record not found for order."}},
                    status=status.HTTP_404_NOT_FOUND,
                )

            payment = next(
                (p for p in payments if p.status in ('COMPLETED', 'REFUNDED')),
                payments[0],
            )
            if payment.status == 'REFUNDED':
                return Response(PaymentDetailSerializer(payment).data, status=status.HTTP_200_OK)

            if payment.status != 'COMPLETED':
                return Response(
                    {
                        "error": {
                            "code": "PAYMENT_NOT_REFUNDABLE",
                            "message": f"Payment in status {payment.status} cannot be refunded.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payment.status = 'REFUNDED'
            payment.refunded_amount_usd = payment.amount_usd
            payment.refund_reference = reason_ref
            payment.refunded_at = now
            payment.save(
                update_fields=[
                    'status',
                    'refunded_amount_usd',
                    'refund_reference',
                    'refunded_at',
                    'updated_at',
                ]
            )
            PaymentTransaction.objects.create(
                payment=payment,
                action='REFUND_COMPLETED',
                raw_data={'reason': reason_ref, 'amount_usd': str(payment.refunded_amount_usd)},
            )

        return Response(PaymentDetailSerializer(payment).data, status=status.HTTP_200_OK)
