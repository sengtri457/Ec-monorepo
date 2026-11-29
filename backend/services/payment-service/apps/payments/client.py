import os
import requests
from django.conf import settings


class OrderServiceUnavailableError(Exception):
    """Raised when order-service cannot be reached or returns an unexpected error."""


def _order_service_url() -> str:
    return (os.environ.get('ORDER_SERVICE_URL') or getattr(settings, 'ORDER_SERVICE_URL', 'http://order-service:8000')).rstrip('/')


def get_internal_headers() -> dict:
    key = os.environ.get('INTERNAL_SERVICE_KEY')
    if key is None:
        key = getattr(settings, 'INTERNAL_SERVICE_KEY', '')
    return {
        'Content-Type': 'application/json',
        'X-Internal-Service-Key': key,
    }


class OrderServiceClient:
    @classmethod
    def get_order_summary(cls, order_id: str, timeout: int = 5) -> dict | None:
        """Fetch authoritative order summary and ownership metadata from order-service."""
        url = f"{_order_service_url()}/internal/orders/{order_id}/summary/"
        try:
            response = requests.get(url, headers=get_internal_headers(), timeout=timeout)
        except requests.RequestException as exc:
            raise OrderServiceUnavailableError("Failed to contact order-service.") from exc

        if response.status_code == 200:
            return response.json()
        if response.status_code == 404:
            return None
        raise OrderServiceUnavailableError(f"Unexpected order-service response: {response.status_code}")

    @classmethod
    def notify_order_paid(cls, order_id: str, payment_id: str = '', timeout: int = 5) -> bool:
        """Notifies Order Service that payment has succeeded."""
        url = f"{_order_service_url()}/internal/orders/{order_id}/status/"
        payload = {
            "payment_status": "PAID",
            "status": "PROCESSING",
            "notes": f"Payment {payment_id} verified successfully."
        }
        try:
            response = requests.patch(url, json=payload, headers=get_internal_headers(), timeout=timeout)
            return response.status_code == 200
        except requests.RequestException:
            return False
