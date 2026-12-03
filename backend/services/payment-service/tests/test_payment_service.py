import uuid
from decimal import Decimal
from unittest.mock import patch
import pytest
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient
from apps.payments.models import Payment

@pytest.fixture
def api_client():
    return APIClient()

@pytest.mark.django_db
class TestPaymentService:

    def test_health_check(self, api_client):
        response = api_client.get('/health/')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['service'] == 'payment-service'
        assert data['status'] == 'healthy'
        assert data['database'] == 'healthy'

    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_create_khqr_payment(self, mock_summary, api_client):
        order_uuid = str(uuid.uuid4())
        mock_summary.return_value = {
            "id": order_uuid,
            "order_number": "CLO-20261121-AABBCC",
            "user_id": None,
            "guest_access_token": "tok-create",
            "total_usd": "45.00",
            "total_khr": 184500,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payload = {
            "order_id": order_uuid,
            "order_number": "CLO-20261121-AABBCC",
            "payment_method": "KHQR",
            "amount_usd": "45.00",
            "amount_khr": 184500
        }
        res = api_client.post('/api/v1/payments/', payload, format='json', HTTP_X_ORDER_TOKEN="tok-create")
        assert res.status_code == status.HTTP_201_CREATED
        data = res.json()
        assert data['order_id'] == order_uuid
        assert data['status'] == 'PENDING'
        assert data['payment_method'] == 'KHQR'
        assert data['khqr_payload'] != ''
        assert data['khqr_md5'] != ''
        assert data['transaction_reference'] == data['khqr_md5']

    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_retrieve_payment_status(self, mock_summary, api_client):
        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-20261121-POLL",
            "user_id": None,
            "guest_access_token": "tok-poll",
            "total_usd": "20.00",
            "total_khr": 82000,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-20261121-POLL",
            payment_method="KHQR",
            amount_usd=Decimal("20.00"),
            amount_khr=82000,
            status="PENDING",
            khqr_md5="abc123md5hash"
        )
        unauth_res = api_client.get(f'/api/v1/payments/{payment.id}/status/')
        assert unauth_res.status_code == status.HTTP_403_FORBIDDEN

        res = api_client.get(f'/api/v1/payments/{payment.id}/status/', HTTP_X_ORDER_TOKEN="tok-poll")
        assert res.status_code == status.HTTP_200_OK
        assert res.json()['status'] == 'PENDING'
        assert res.json()['khqr_md5'] == 'abc123md5hash'

    @patch('apps.payments.client.OrderServiceClient.notify_order_paid')
    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_verify_payment_success_and_notify_order(self, mock_summary, mock_notify, api_client):
        mock_notify.return_value = True
        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-20261121-VERIFY",
            "user_id": None,
            "guest_access_token": "tok-verify",
            "total_usd": "30.00",
            "total_khr": 123000,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-20261121-VERIFY",
            payment_method="KHQR",
            amount_usd=Decimal("30.00"),
            status="PENDING"
        )

        with override_settings(DEBUG=True):
            res = api_client.post(f'/api/v1/payments/{payment.id}/verify/', format='json', HTTP_X_ORDER_TOKEN="tok-verify")
            assert res.status_code == status.HTTP_200_OK
            assert res.json()['status'] == 'SUCCESS'

            payment.refresh_from_db()
            assert payment.status == 'COMPLETED'
            assert payment.paid_at is not None
            mock_notify.assert_called_once_with(order_id=str(order_uuid), payment_id=str(payment.id))

            # Test idempotency: second call does not re-transition
            res2 = api_client.post(f'/api/v1/payments/{payment.id}/verify/', format='json', HTTP_X_ORDER_TOKEN="tok-verify")
            assert res2.status_code == status.HTTP_200_OK
            assert 'already verified' in res2.json()['message'].lower()

    @patch('apps.payments.client.OrderServiceClient.notify_order_paid')
    def test_verify_payment_production_requires_auth(self, mock_notify, api_client, monkeypatch):
        mock_notify.return_value = True
        monkeypatch.setenv("ALLOW_DEMO_PAYMENT_VERIFICATION", "false")
        order_uuid = uuid.uuid4()
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-20261121-PRODSEC",
            payment_method="KHQR",
            amount_usd=Decimal("50.00"),
            status="PENDING"
        )

        with override_settings(DEBUG=False):
            # Unauthenticated public call is rejected in production
            res = api_client.post(f'/api/v1/payments/{payment.id}/verify/', format='json')
            assert res.status_code == status.HTTP_403_FORBIDDEN
            assert "error" in res.json()

            # Call with internal service key is accepted
            res_internal = api_client.post(
                f'/api/v1/payments/{payment.id}/verify/',
                format='json',
                HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026"
            )
            assert res_internal.status_code == status.HTTP_200_OK
            assert res_internal.json()['status'] == 'SUCCESS'

    @patch('apps.payments.client.OrderServiceClient.notify_order_paid')
    def test_callback_idempotency(self, mock_notify, api_client):
        mock_notify.return_value = True
        order_uuid = uuid.uuid4()
        md5_test = "cb_test_md5_hash_999"
        payment = Payment.objects.create(
            order_id=order_uuid,
            payment_method="KHQR",
            amount_usd=Decimal("15.00"),
            status="PENDING",
            khqr_md5=md5_test,
            transaction_reference=md5_test
        )

        callback_payload = {"md5": md5_test, "status": "SUCCESS"}
        res = api_client.post(
            '/internal/payments/callback/',
            callback_payload,
            format='json',
            HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
        )
        assert res.status_code == status.HTTP_200_OK
        payment.refresh_from_db()
        assert payment.status == 'COMPLETED'

        # Duplicate callback test
        res_dupe = api_client.post(
            '/internal/payments/callback/',
            callback_payload,
            format='json',
            HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
        )
        assert res_dupe.status_code == status.HTTP_200_OK
        assert 'already processed' in res_dupe.json()['message'].lower()

    def test_khqr_generate_utility(self, api_client):
        res = api_client.post('/api/v1/payments/khqr/generate/', {
            "amount": "10.50",
            "currency": "USD",
            "bill_number": "INV-1001"
        }, format='json')
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "qr_payload" in data
        assert "md5" in data
        assert data["currency"] == "USD"

    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_create_payment_rejects_tampered_amount_and_negative_amount(self, mock_summary, api_client):
        order_uuid = str(uuid.uuid4())
        mock_summary.return_value = {
            "id": order_uuid,
            "order_number": "CLO-20261129-PAY1",
            "user_id": None,
            "guest_access_token": "tok-123",
            "total_usd": "85.00",
            "total_khr": 348500,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        neg_res = api_client.post('/api/v1/payments/', {
            "order_id": order_uuid,
            "payment_method": "KHQR",
            "amount_usd": "-5.00",
        }, format='json', HTTP_X_ORDER_TOKEN="tok-123")
        assert neg_res.status_code == status.HTTP_400_BAD_REQUEST

        tamper_res = api_client.post('/api/v1/payments/', {
            "order_id": order_uuid,
            "payment_method": "KHQR",
            "amount_usd": "0.01",
        }, format='json', HTTP_X_ORDER_TOKEN="tok-123")
        assert tamper_res.status_code == status.HTTP_400_BAD_REQUEST

    def test_verify_payment_fails_closed_when_debug_false_and_env_unset(self, api_client, monkeypatch):
        monkeypatch.delenv("ALLOW_DEMO_PAYMENT_VERIFICATION", raising=False)
        payment = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-20261129-FAILCLOSED",
            payment_method="KHQR",
            amount_usd=Decimal("50.00"),
            status="PENDING",
        )
        with override_settings(DEBUG=False):
            res = api_client.post(f'/api/v1/payments/{payment.id}/verify/', format='json')
            assert res.status_code == status.HTTP_403_FORBIDDEN

    @patch('apps.payments.client.OrderServiceClient.notify_order_paid')
    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_verify_payment_rolls_back_when_order_notify_fails(self, mock_summary, mock_notify, api_client):
        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-20261129-ROLLBACK",
            "user_id": None,
            "guest_access_token": "tok-rb",
            "total_usd": "30.00",
            "total_khr": 123000,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        mock_notify.return_value = False
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-20261129-ROLLBACK",
            payment_method="KHQR",
            amount_usd=Decimal("30.00"),
            status="PENDING",
        )
        with override_settings(DEBUG=True):
            res = api_client.post(
                f'/api/v1/payments/{payment.id}/verify/',
                format='json',
                HTTP_X_ORDER_TOKEN="tok-rb",
            )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        payment.refresh_from_db()
        assert payment.status == "PENDING"

    def test_callback_requires_internal_service_key(self, api_client):
        Payment.objects.create(
            order_id=uuid.uuid4(),
            payment_method="KHQR",
            amount_usd=Decimal("15.00"),
            status="PENDING",
            khqr_md5="cb_sec_test",
            transaction_reference="cb_sec_test",
        )
        res = api_client.post('/internal/payments/callback/', {"md5": "cb_sec_test"}, format='json')
        assert res.status_code == status.HTTP_403_FORBIDDEN

    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_create_payment_rejects_cancelled_order(self, mock_summary, api_client):
        order_uuid = str(uuid.uuid4())
        mock_summary.return_value = {
            "id": order_uuid,
            "order_number": "CLO-20261130-CANC",
            "user_id": None,
            "guest_access_token": "tok-canc",
            "total_usd": "45.00",
            "total_khr": 184500,
            "payment_status": "UNPAID",
            "status": "CANCELLED",
        }
        res = api_client.post('/api/v1/payments/', {
            "order_id": order_uuid,
            "payment_method": "KHQR",
            "amount_usd": "45.00",
        }, format='json', HTTP_X_ORDER_TOKEN="tok-canc")
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_payment_order_by_uuid_authorizes_before_404(self, mock_summary, api_client):
        order_uuid = str(uuid.uuid4())
        mock_summary.return_value = {
            "id": order_uuid,
            "order_number": "CLO-20261130-ENUM",
            "user_id": 999,
            "guest_access_token": "tok-secret",
            "total_usd": "45.00",
            "total_khr": 184500,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        # Caller does not present matching token or user_id; should be rejected with 403, not 404
        res = api_client.get(f'/api/v1/payments/order/{order_uuid}/')
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_khqr_generate_rejects_invalid_and_non_positive_amounts(self, api_client):
        res_bad = api_client.post('/api/v1/payments/khqr/generate/', {
            "amount": "abc",
            "currency": "USD",
        }, format='json')
        assert res_bad.status_code == status.HTTP_400_BAD_REQUEST

        res_neg = api_client.post('/api/v1/payments/khqr/generate/', {
            "amount": "-10",
            "currency": "USD",
        }, format='json')
        assert res_neg.status_code == status.HTTP_400_BAD_REQUEST

        res_zero = api_client.post('/api/v1/payments/khqr/generate/', {
            "amount": "0",
            "currency": "USD",
        }, format='json')
        assert res_zero.status_code == status.HTTP_400_BAD_REQUEST

        res_curr = api_client.post('/api/v1/payments/khqr/generate/', {
            "amount": "10",
            "currency": "EUR",
        }, format='json')
        assert res_curr.status_code == status.HTTP_400_BAD_REQUEST

