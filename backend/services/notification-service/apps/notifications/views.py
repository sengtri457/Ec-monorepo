import logging
import os
import smtplib
from email.message import EmailMessage
import requests
from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.core.admin_permissions import decode_bearer_payload
from apps.core.permissions import IsInternalService, has_valid_internal_key
from apps.notifications.models import Notification
from apps.notifications.serializers import NotificationInputSerializer, NotificationSerializer

logger = logging.getLogger(__name__)


class IsAuthenticatedOrInternalService(permissions.BasePermission):
    """Allow access only to internal callers or JWT-authenticated users."""

    def has_permission(self, request, view):
        if has_valid_internal_key(request):
            request.is_internal_caller = True
            request.jwt_payload = None
            return True

        payload = decode_bearer_payload(request)
        if not payload:
            raise PermissionDenied("Authentication credentials were not provided.")

        request.is_internal_caller = False
        request.jwt_payload = payload
        return True


def _scoped_notification_queryset(request):
    qs = Notification.objects.all()
    payload = getattr(request, 'jwt_payload', None) or {}
    is_privileged = getattr(request, 'is_internal_caller', False) or payload.get('is_staff') or payload.get('is_superuser')

    if is_privileged:
        user_id = request.query_params.get('user_id')
        if user_id:
            qs = qs.filter(user_id=user_id)
    else:
        token_user_id = payload.get('user_id')
        if not token_user_id:
            return Notification.objects.none()
        qs = qs.filter(user_id=token_user_id)

    order_id = request.query_params.get('order_id')
    if order_id:
        qs = qs.filter(order_id=order_id)

    channel = request.query_params.get('channel')
    if channel:
        qs = qs.filter(channel=channel.upper())

    event_type = request.query_params.get('event_type')
    if event_type:
        qs = qs.filter(event_type=event_type.upper())

    unread_only = request.query_params.get('unread_only')
    if unread_only is not None:
        normalized = unread_only.strip().lower()
        if normalized in ('true', '1', 'yes'):
            qs = qs.filter(is_read=False)
        elif normalized in ('false', '0', 'no'):
            qs = qs.filter(is_read=True)

    return qs


def _dispatch_notification(notification: Notification) -> None:
    if notification.channel == 'ADMIN_IN_APP':
        return

    if notification.channel == 'TELEGRAM':
        bot_token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
        chat_id = os.environ.get('TELEGRAM_CHAT_ID', '').strip() or notification.recipient.strip()
        if bot_token and chat_id:
            text = f"{notification.subject}\n{notification.message}".strip() if notification.subject else notification.message
            resp = requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={"chat_id": chat_id, "text": text},
                timeout=5,
            )
            if not resp.ok:
                raise RuntimeError(f"Telegram API returned status {resp.status_code}")
            return

    elif notification.channel == 'EMAIL':
        smtp_user = os.environ.get('SMTP_USER', '').strip()
        smtp_password = os.environ.get('SMTP_PASSWORD', '').strip()
        if smtp_user and smtp_password:
            smtp_host = os.environ.get('SMTP_HOST', 'smtp.gmail.com').strip()
            smtp_port = int(os.environ.get('SMTP_PORT', '587'))
            msg = EmailMessage()
            msg['Subject'] = notification.subject or 'Order Update'
            msg['From'] = smtp_user
            msg['To'] = notification.recipient
            msg.set_content(notification.message)
            with smtplib.SMTP(smtp_host, smtp_port, timeout=5) as server:
                server.starttls()
                server.login(smtp_user, smtp_password)
                server.send_message(msg)
            return

    logger.info("Simulated %s notification %s (provider credentials not configured)", notification.channel, notification.id)


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        db_status = "healthy"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception as exc:
            logger.exception("Notification service health check database error")
            db_status = f"unhealthy: {exc}" if settings.DEBUG else "unhealthy"

        return Response({
            "service": "notification-service",
            "status": "healthy" if db_status == "healthy" else "degraded",
            "database": db_status,
            "timestamp": timezone.now().isoformat()
        }, status=status.HTTP_200_OK if db_status == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE)


class CreateNotificationView(APIView):
    permission_classes = [IsInternalService]

    def post(self, request):
        serializer = NotificationInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        raw_idem_key = data.get('idempotency_key')
        idempotency_key = raw_idem_key.strip() if isinstance(raw_idem_key, str) and raw_idem_key.strip() else None

        if idempotency_key:
            existing = Notification.objects.filter(idempotency_key=idempotency_key).first()
            if existing:
                return Response(NotificationSerializer(existing).data, status=status.HTTP_200_OK)

        try:
            with transaction.atomic():
                notification = Notification.objects.create(
                    user_id=data.get('user_id'),
                    order_id=data.get('order_id'),
                    order_number=data.get('order_number', ''),
                    channel=data.get('channel', 'TELEGRAM'),
                    event_type=data.get('event_type', ''),
                    idempotency_key=idempotency_key,
                    recipient=data['recipient'],
                    subject=data.get('subject', ''),
                    message=data['message'],
                    metadata=data.get('metadata') or {},
                    status='PENDING',
                )
        except IntegrityError:
            if idempotency_key:
                existing = Notification.objects.filter(idempotency_key=idempotency_key).first()
                if existing:
                    return Response(NotificationSerializer(existing).data, status=status.HTTP_200_OK)
            raise

        try:
            _dispatch_notification(notification)
            notification.status = 'SENT'
            notification.sent_at = timezone.now()
            notification.save(update_fields=['status', 'sent_at'])
        except (requests.RequestException, smtplib.SMTPException, OSError, RuntimeError, ValueError) as exc:
            logger.warning("Failed to dispatch notification %s: %s", notification.id, exc)
            notification.status = 'FAILED'
            notification.error_message = str(exc)
            notification.save(update_fields=['status', 'error_message'])

        return Response(NotificationSerializer(notification).data, status=status.HTTP_201_CREATED)


class NotificationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticatedOrInternalService]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return _scoped_notification_queryset(self.request)


class NotificationUnreadCountView(APIView):
    permission_classes = [IsAuthenticatedOrInternalService]

    def get(self, request):
        unread_count = _scoped_notification_queryset(request).filter(is_read=False).count()
        return Response({'unread_count': unread_count}, status=status.HTTP_200_OK)


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticatedOrInternalService]

    def patch(self, request, id):
        notification = _scoped_notification_queryset(request).filter(id=id).first()
        if not notification:
            return Response({'error': 'Notification not found.'}, status=status.HTTP_404_NOT_FOUND)
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=['is_read', 'read_at'])
        return Response(NotificationSerializer(notification).data, status=status.HTTP_200_OK)


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticatedOrInternalService]

    def post(self, request):
        qs = _scoped_notification_queryset(request).filter(is_read=False)
        body_channel = request.data.get('channel') if isinstance(request.data, dict) else None
        if body_channel:
            qs = qs.filter(channel=str(body_channel).upper())
        updated = qs.update(is_read=True, read_at=timezone.now())
        return Response({'updated': updated}, status=status.HTTP_200_OK)


class NotificationDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticatedOrInternalService]
    serializer_class = NotificationSerializer
    lookup_field = 'id'

    def get_queryset(self):
        return _scoped_notification_queryset(self.request)
