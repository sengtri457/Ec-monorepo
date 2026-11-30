import uuid
from unittest.mock import Mock, patch
import jwt
import pytest
from django.conf import settings
from rest_framework import status
from rest_framework.test import APIClient
from apps.notifications.models import Notification


@pytest.fixture
def api_client():
    return APIClient()


def _make_jwt(user_id: int, is_staff: bool = False) -> str:
    secret = getattr(settings, 'JWT_SECRET_KEY', settings.SECRET_KEY)
    return jwt.encode(
        {"user_id": user_id, "email": f"u{user_id}@example.com", "is_staff": is_staff, "token_type": "access"},
        secret,
        algorithm="HS256",
    )


@pytest.mark.django_db
class TestNotificationService:

    def test_health_check(self, api_client):
        response = api_client.get('/health/')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['service'] == 'notification-service'
        assert data['status'] == 'healthy'
        assert data['database'] == 'healthy'

    def test_create_and_dispatch_notification(self, api_client):
        order_uuid = str(uuid.uuid4())
        payload = {
            "user_id": 5,
            "order_id": order_uuid,
            "channel": "TELEGRAM",
            "recipient": "@customer_telegram",
            "subject": "Order Confirmed",
            "message": "Your order has been paid and confirmed!"
        }
        unauth_res = api_client.post('/internal/notifications/', payload, format='json')
        assert unauth_res.status_code == status.HTTP_403_FORBIDDEN

        res = api_client.post(
            '/internal/notifications/',
            payload,
            format='json',
            HTTP_X_INTERNAL_SERVICE_KEY='ec-internal-shared-secret-key-2026'
        )
        assert res.status_code == status.HTTP_201_CREATED
        data = res.json()
        assert data['recipient'] == "@customer_telegram"
        assert data['status'] == "SENT"
        assert data['sent_at'] is not None
        assert Notification.objects.filter(id=data['id']).exists()

    def test_telegram_dispatch_failure_records_failed_status(self, api_client, monkeypatch):
        monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "bot-token-123")
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "999999")
        mock_resp = Mock(ok=False, status_code=500, text="Telegram gateway error")

        with patch("apps.notifications.views.requests.post", return_value=mock_resp):
            res = api_client.post(
                '/internal/notifications/',
                {
                    "user_id": 5,
                    "channel": "TELEGRAM",
                    "recipient": "@customer_telegram",
                    "message": "Failed test",
                },
                format='json',
                HTTP_X_INTERNAL_SERVICE_KEY='ec-internal-shared-secret-key-2026',
            )
        assert res.status_code == status.HTTP_201_CREATED
        assert res.json()['status'] == "FAILED"
        assert "500" in res.json()['error_message']

    def test_notification_list_and_detail_privacy_scoped(self, api_client):
        n_user10 = Notification.objects.create(
            user_id=10,
            channel="EMAIL",
            recipient="client10@example.com",
            subject="Invoice Available",
            message="Please find your invoice attached.",
            status="SENT"
        )
        n_user20 = Notification.objects.create(
            user_id=20,
            channel="EMAIL",
            recipient="client20@example.com",
            subject="Private Order",
            message="User 20 secret.",
            status="SENT"
        )

        # Unauthenticated blocked
        assert api_client.get('/api/v1/notifications/').status_code == status.HTTP_403_FORBIDDEN
        assert api_client.get(f'/api/v1/notifications/{n_user10.id}/').status_code == status.HTTP_403_FORBIDDEN

        # Customer 10 sees only user_id=10 even if passing ?user_id=20
        token_10 = _make_jwt(10)
        list_res = api_client.get(
            '/api/v1/notifications/?user_id=20',
            HTTP_AUTHORIZATION=f"Bearer {token_10}",
        )
        assert list_res.status_code == status.HTTP_200_OK
        results = list_res.json()['results'] if 'results' in list_res.json() else list_res.json()
        assert len(results) == 1
        assert results[0]['id'] == str(n_user10.id)

        # Cross-user detail blocked
        cross_detail = api_client.get(
            f'/api/v1/notifications/{n_user20.id}/',
            HTTP_AUTHORIZATION=f"Bearer {token_10}",
        )
        assert cross_detail.status_code == status.HTTP_404_NOT_FOUND

        # Own detail allowed
        own_detail = api_client.get(
            f'/api/v1/notifications/{n_user10.id}/',
            HTTP_AUTHORIZATION=f"Bearer {token_10}",
        )
        assert own_detail.status_code == status.HTTP_200_OK
        assert own_detail.json()['recipient'] == "client10@example.com"

        # Staff can filter by user_id
        staff_token = _make_jwt(1, is_staff=True)
        staff_list = api_client.get(
            '/api/v1/notifications/?user_id=20',
            HTTP_AUTHORIZATION=f"Bearer {staff_token}",
        )
        assert staff_list.status_code == status.HTTP_200_OK
        staff_results = staff_list.json()['results'] if 'results' in staff_list.json() else staff_list.json()
        assert len(staff_results) == 1
        assert staff_results[0]['id'] == str(n_user20.id)

    def test_notification_list_empty_when_token_lacks_user_id(self, api_client):
        # Guest notification created without user_id
        Notification.objects.create(
            user_id=None,
            channel="EMAIL",
            recipient="guest@example.com",
            subject="Guest Confirmation",
            message="Secret guest confirmation message",
            status="SENT",
        )
        secret = getattr(settings, 'JWT_SECRET_KEY', settings.SECRET_KEY)
        no_uid_token = jwt.encode(
            {"email": "anonymous@example.com", "token_type": "access"},
            secret,
            algorithm="HS256",
        )
        res = api_client.get(
            '/api/v1/notifications/',
            HTTP_AUTHORIZATION=f"Bearer {no_uid_token}",
        )
        assert res.status_code == status.HTTP_200_OK
        results = res.json()['results'] if 'results' in res.json() else res.json()
        assert results == []

