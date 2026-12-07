import logging
import os
import requests
from django.conf import settings
from rest_framework.exceptions import ValidationError

logger = logging.getLogger(__name__)

PRODUCT_SERVICE_URL = os.environ.get('PRODUCT_SERVICE_URL', 'http://product-service:8000')
PAYMENT_SERVICE_URL = os.environ.get('PAYMENT_SERVICE_URL', 'http://payment-service:8000')
NOTIFICATION_SERVICE_URL = os.environ.get('NOTIFICATION_SERVICE_URL', 'http://notification-service:8000')

def get_internal_headers() -> dict:
    key = os.environ.get('INTERNAL_SERVICE_KEY')
    if key is None:
        key = getattr(settings, 'INTERNAL_SERVICE_KEY', '')
    return {
        'Content-Type': 'application/json',
        'X-Internal-Service-Key': key,
    }

class ProductServiceClient:
    @classmethod
    def reserve_stock(cls, items: list, order_id: str = '', timeout: int = 5) -> dict:
        """
        Requests an atomic stock reservation from Product Service.
        """
        url = f"{PRODUCT_SERVICE_URL.rstrip('/')}/internal/inventory/reservations/"
        payload = {
            "order_id": order_id,
            "items": items,
            "ttl_minutes": 15
        }
        try:
            response = requests.post(url, json=payload, headers=get_internal_headers(), timeout=timeout)
            if response.status_code == 201:
                return response.json()
            error_data = response.json()
            message = error_data.get('error', {}).get('message', 'Stock reservation failed.')
            raise ValidationError(message)
        except requests.RequestException as e:
            raise ValidationError(f"Product Service unavailable: {str(e)}")

    @classmethod
    def release_stock(cls, reservation_id: str, allow_restock_confirmed: bool = True, timeout: int = 5) -> bool:
        """
        Compensating transaction: releases previously reserved stock.
        """
        url = f"{PRODUCT_SERVICE_URL.rstrip('/')}/internal/inventory/reservations/{reservation_id}/release/"
        try:
            response = requests.post(
                url,
                json={"allow_restock_confirmed": allow_restock_confirmed},
                headers=get_internal_headers(),
                timeout=timeout
            )
            return response.status_code == 200
        except requests.RequestException:
            return False

    @classmethod
    def confirm_stock(cls, reservation_id: str, timeout: int = 5) -> bool:
        """
        Confirms deduction of reserved stock.
        """
        url = f"{PRODUCT_SERVICE_URL.rstrip('/')}/internal/inventory/reservations/{reservation_id}/confirm/"
        try:
            response = requests.post(url, headers=get_internal_headers(), timeout=timeout)
            return response.status_code == 200
        except requests.RequestException:
            return False

    @classmethod
    def extend_stock(cls, reservation_id: str, ttl_minutes: int = 15, timeout: int = 5) -> tuple[bool, int]:
        """
        Extends TTL of a pending stock reservation.
        """
        url = f"{PRODUCT_SERVICE_URL.rstrip('/')}/internal/inventory/reservations/{reservation_id}/extend/"
        try:
            response = requests.post(
                url,
                json={"ttl_minutes": ttl_minutes},
                headers=get_internal_headers(),
                timeout=timeout,
            )
            return response.status_code == 200, response.status_code
        except requests.RequestException:
            return False, 503

class NotificationServiceClient:
    @classmethod
    def send_order_confirmation(cls, order, recipient=None, channel='EMAIL', timeout: int = 5) -> bool:
        """
        Dispatches order confirmation notification via Notification Service.
        """
        recipient_target = recipient or order.customer_email or order.customer_phone
        if not recipient_target:
            return False

        url = f"{NOTIFICATION_SERVICE_URL.rstrip('/')}/internal/notifications/"
        payload = {
            "user_id": order.user_id,
            "order_id": str(order.id),
            "channel": channel,
            "recipient": recipient_target,
            "subject": f"Order Confirmation - {order.order_number}",
            "message": f"Hi {order.customer_name}, your order #{order.order_number} for ${order.total_usd} has been confirmed."
        }
        try:
            response = requests.post(url, json=payload, headers=get_internal_headers(), timeout=timeout)
            return response.status_code == 201
        except requests.RequestException:
            return False

    @classmethod
    def notify_admin_new_order(
        cls,
        order,
        payment_method: str = 'KHQR',
        event_type: str = 'NEW_ORDER_PLACED',
        timeout: int = 5,
    ) -> bool:
        url = f"{NOTIFICATION_SERVICE_URL.rstrip('/')}/internal/notifications/"
        item_count = order.items.count()
        headlines = {
            'NEW_ORDER_COD': 'New COD Order',
            'NEW_ORDER_PLACED': 'New Order Placed',
            'ORDER_PAID': f'Order Paid ({payment_method})',
        }
        headline = headlines.get(event_type, 'New Order')
        subject = f"{headline}: {order.order_number}"
        summary = (
            f"Order: {order.order_number}\n"
            f"Customer: {order.customer_name} ({order.customer_phone})\n"
            f"Payment: {payment_method} ({order.payment_status})\n"
            f"Location: {order.city_province}\n"
            f"Items: {item_count} | Total: ${order.total_usd} USD"
        )
        metadata = {
            'customer_name': order.customer_name,
            'customer_phone': order.customer_phone,
            'city_province': order.city_province,
            'total_usd': str(order.total_usd),
            'payment_method': payment_method,
            'payment_status': order.payment_status,
            'item_count': item_count,
        }

        dispatched_any = False
        for channel, recipient, prefix in (
            ('ADMIN_IN_APP', 'admin-dashboard', 'admin-inapp'),
            ('TELEGRAM', 'admin-telegram', 'admin-tg'),
        ):
            payload = {
                'order_id': str(order.id),
                'order_number': order.order_number,
                'channel': channel,
                'event_type': event_type,
                'idempotency_key': f"{prefix}:{event_type}:{order.id}",
                'recipient': recipient,
                'subject': subject,
                'message': summary,
                'metadata': metadata,
            }
            try:
                response = requests.post(url, json=payload, headers=get_internal_headers(), timeout=timeout)
                if response.status_code in (200, 201):
                    dispatched_any = True
            except requests.RequestException as exc:
                logger.warning("Failed to dispatch %s alert for %s: %s", channel, order.order_number, exc)
        return dispatched_any


class PaymentServiceClient:
    @classmethod
    def refund_order(cls, order_id: str, reason: str = '', timeout: int = 5) -> bool:
        """
        Triggers an idempotent refund on payment-service for a paid order.
        """
        url = f"{PAYMENT_SERVICE_URL.rstrip('/')}/internal/payments/order/{order_id}/refund/"
        try:
            response = requests.post(
                url,
                json={"reason": reason},
                headers=get_internal_headers(),
                timeout=timeout,
            )
            return response.status_code == 200
        except requests.RequestException as exc:
            logger.warning("Failed to refund payment for order %s: %s", order_id, exc)
            return False
