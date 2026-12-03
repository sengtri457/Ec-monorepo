import hmac
import logging
import os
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
        return jwt.decode(parts[1], secret, algorithms=['HS256'])
    except jwt.PyJWTError:
        return None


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

            existing_pending = Payment.objects.filter(
                order_id=order_id,
                status='PENDING'
            ).first()
            if existing_pending:
                return Response(PaymentDetailSerializer(existing_pending).data, status=status.HTTP_200_OK)

            payment = Payment.objects.create(
                order_id=order_id,
                order_number=order_number,
                payment_method=payment_method,
                amount_usd=authoritative_usd,
                amount_khr=amount_khr,
                status='PENDING'
            )

            if payment_method == 'KHQR':
                bakong_account = getattr(settings, 'BAKONG_ACCOUNT_ID', 'clothes@abaa')
                merchant_name = getattr(settings, 'BAKONG_MERCHANT_NAME', 'Clothes Apparel Co')
                merchant_city = getattr(settings, 'BAKONG_MERCHANT_CITY', 'Phnom Penh')
                phone_number = getattr(settings, 'BAKONG_PHONE_NUMBER', '')

                payload = generate_khqr_payload(
                    bakong_account_id=bakong_account,
                    merchant_name=merchant_name,
                    merchant_city=merchant_city,
                    amount=authoritative_usd,
                    currency='USD',
                    bill_number=order_number or str(order_id)[:8],
                    store_label=merchant_name,
                    phone_number=phone_number
                )
                md5_hash = generate_khqr_md5(payload)
                payment.khqr_payload = payload
                payment.khqr_md5 = md5_hash
                payment.transaction_reference = md5_hash
                payment.save(update_fields=['khqr_payload', 'khqr_md5', 'transaction_reference'])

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


def _complete_payment_and_notify(payment_id, action_name: str, raw_data: dict) -> tuple[Payment | None, bool, str | None]:
    """
    Atomically lock and mark a payment COMPLETED, then notify order-service.
    Returns (payment, was_already_completed, error_message). Rolls back on sync failure.
    """
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(id=payment_id)
        if payment.status == 'COMPLETED':
            return payment, True, None

        payment.status = 'COMPLETED'
        payment.paid_at = timezone.now()
        payment.save(update_fields=['status', 'paid_at'])

        PaymentTransaction.objects.create(
            payment=payment,
            action=action_name,
            raw_data=raw_data,
        )

        if not OrderServiceClient.notify_order_paid(
            order_id=str(payment.order_id),
            payment_id=str(payment.id),
        ):
            transaction.set_rollback(True)
            return None, False, "Order service synchronization failed."

    return payment, False, None


class PaymentVerifyView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, id):
        payment_lookup = Payment.objects.filter(id=id).first()
        if not payment_lookup:
            return Response({"error": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)

        is_internal = has_valid_internal_key(request)
        if not is_internal:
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

        action_name = 'VERIFIED_SUCCESSFUL' if is_internal else 'SIMULATED_DEMO_VERIFIED'
        payment, already_completed, sync_error = _complete_payment_and_notify(
            id,
            action_name,
            request.data or {'status': 'COMPLETED', 'mode': action_name},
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
