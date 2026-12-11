import datetime
import uuid
from decimal import Decimal
from unittest.mock import Mock, patch
import pytest
from django.test import override_settings
from django.utils import timezone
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

    @patch('apps.payments.views.OrderServiceClient.notify_order_paid', return_value=True)
    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    @patch('apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5')
    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=True)
    def test_status_poll_auto_settles_when_bakong_reports_paid(
        self, mock_configured, mock_bakong_check, mock_summary, mock_notify, api_client
    ):
        from apps.payments.providers import BakongCheckResult

        order_uuid = str(uuid.uuid4())
        mock_summary.return_value = {
            "id": order_uuid,
            "order_number": "CLO-20261205-PAY001",
            "user_id": None,
            "guest_access_token": "tok-bakong-1",
            "total_usd": "35.00",
            "total_khr": 143500,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        create_res = api_client.post(
            '/api/v1/payments/',
            {"order_id": order_uuid, "payment_method": "KHQR", "amount_usd": "35.00"},
            format='json',
            HTTP_X_ORDER_TOKEN="tok-bakong-1",
        )
        assert create_res.status_code == status.HTTP_201_CREATED
        payment_id = create_res.json()['id']
        assert create_res.json()['expires_at'] is not None

        mock_bakong_check.return_value = BakongCheckResult(
            paid=True,
            provider_reference="bakong-tx-hash-001",
            raw_response={"responseCode": 0, "data": {"hash": "bakong-tx-hash-001", "amount": 35.0, "currency": "USD"}},
        )

        poll_res = api_client.get(
            f'/api/v1/payments/{payment_id}/status/',
            HTTP_X_ORDER_TOKEN="tok-bakong-1",
        )
        assert poll_res.status_code == status.HTTP_200_OK
        assert poll_res.json()['status'] == 'COMPLETED'
        assert poll_res.json()['provider_reference'] == 'bakong-tx-hash-001'
        mock_notify.assert_called_once_with(order_id=order_uuid, payment_id=payment_id)

    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    @patch('apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5')
    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=True)
    def test_status_poll_respects_bakong_cooldown(
        self, mock_configured, mock_bakong_check, mock_summary, api_client
    ):
        from apps.payments.providers import BakongCheckResult

        order_uuid = str(uuid.uuid4())
        mock_summary.return_value = {
            "id": order_uuid,
            "order_number": "CLO-20261205-COOL",
            "user_id": None,
            "guest_access_token": "tok-cool",
            "total_usd": "22.00",
            "total_khr": 90200,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payment_id = api_client.post(
            '/api/v1/payments/',
            {"order_id": order_uuid, "payment_method": "KHQR", "amount_usd": "22.00"},
            format='json',
            HTTP_X_ORDER_TOKEN="tok-cool",
        ).json()['id']
        mock_bakong_check.return_value = BakongCheckResult(paid=False, raw_response={"responseCode": 1})

        r1 = api_client.get(f'/api/v1/payments/{payment_id}/status/', HTTP_X_ORDER_TOKEN="tok-cool")
        r2 = api_client.get(f'/api/v1/payments/{payment_id}/status/', HTTP_X_ORDER_TOKEN="tok-cool")
        assert r1.status_code == status.HTTP_200_OK
        assert r2.status_code == status.HTTP_200_OK
        assert mock_bakong_check.call_count == 1

    @patch('apps.payments.views.OrderServiceClient.extend_order_reservation', return_value=(True, "OK"))
    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    def test_khqr_expiry_and_refresh_rotates_payload_and_extends_expiry(self, mock_summary, mock_extend, api_client):
        order_uuid = str(uuid.uuid4())
        mock_summary.return_value = {
            "id": order_uuid,
            "order_number": "CLO-20261205-PAY002",
            "user_id": None,
            "guest_access_token": "tok-refresh",
            "total_usd": "20.00",
            "total_khr": 82000,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        created = api_client.post(
            '/api/v1/payments/',
            {"order_id": order_uuid, "payment_method": "KHQR", "amount_usd": "20.00"},
            format='json',
            HTTP_X_ORDER_TOKEN="tok-refresh",
        ).json()

        Payment.objects.filter(id=created['id']).update(
            expires_at=timezone.now() - datetime.timedelta(minutes=2)
        )

        expired_res = api_client.get(
            f"/api/v1/payments/{created['id']}/status/",
            HTTP_X_ORDER_TOKEN="tok-refresh",
        )
        assert expired_res.status_code == status.HTTP_200_OK
        assert expired_res.json()['status'] == 'EXPIRED'
        assert expired_res.json()['is_expired'] is True

        refresh_res = api_client.post(
            f"/api/v1/payments/{created['id']}/refresh/",
            HTTP_X_ORDER_TOKEN="tok-refresh",
        )
        assert refresh_res.status_code == status.HTTP_200_OK
        refreshed = refresh_res.json()
        assert refreshed['status'] == 'PENDING'
        assert refreshed['is_expired'] is False
        assert refreshed['khqr_payload'] != created['khqr_payload']
        assert refreshed['khqr_md5'] != created['khqr_md5']

    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    @patch('apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5')
    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=True)
    def test_verify_uses_live_bakong_when_configured_and_rejects_unpaid(
        self, mock_configured, mock_bakong_check, mock_summary, api_client
    ):
        from apps.payments.providers import BakongCheckResult

        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-20261205-UNPAID",
            "user_id": None,
            "guest_access_token": "tok-unpaid",
            "total_usd": "40.00",
            "total_khr": 164000,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-20261205-UNPAID",
            payment_method="KHQR",
            amount_usd=Decimal("40.00"),
            status="PENDING",
            khqr_md5="md5-unpaid-test",
            expires_at=timezone.now() + datetime.timedelta(minutes=10),
        )
        mock_bakong_check.return_value = BakongCheckResult(paid=False, raw_response={"responseCode": 1})

        res = api_client.post(
            f'/api/v1/payments/{payment.id}/verify/',
            format='json',
            HTTP_X_ORDER_TOKEN="tok-unpaid",
        )
        assert res.status_code == status.HTTP_402_PAYMENT_REQUIRED
        assert res.json()['error']['code'] == 'PAYMENT_NOT_YET_RECEIVED'
        payment.refresh_from_db()
        assert payment.status == 'PENDING'

    def test_bakong_provider_validates_amount_currency_and_errors(self, monkeypatch):
        from apps.payments.providers import BakongOpenAPIProvider, BakongProviderError

        monkeypatch.setenv("BAKONG_API_TOKEN", "live-test-token")  # gitleaks:allow
        monkeypatch.setenv("BAKONG_API_URL", "https://api-bakong.nbc.gov.kh/v1/")

        ok_resp = Mock(status_code=200)
        ok_resp.json.return_value = {
            "responseCode": 0,
            "data": {"hash": "tx-ok-1", "amount": 25.0, "currency": "USD"},
        }
        with patch("apps.payments.providers.requests.post", return_value=ok_resp):
            res = BakongOpenAPIProvider.check_transaction_by_md5(
                "md5-1", expected_amount=Decimal("25.00"), expected_currency="USD"
            )
            assert res.paid is True
            assert res.provider_reference == "tx-ok-1"

        mismatch_resp = Mock(status_code=200)
        mismatch_resp.json.return_value = {
            "responseCode": 0,
            "data": {"hash": "tx-low", "amount": 1.0, "currency": "USD"},
        }
        with patch("apps.payments.providers.requests.post", return_value=mismatch_resp):
            res_low = BakongOpenAPIProvider.check_transaction_by_md5(
                "md5-1", expected_amount=Decimal("25.00"), expected_currency="USD"
            )
            assert res_low.paid is False

        err_resp = Mock(status_code=502)
        with patch("apps.payments.providers.requests.post", return_value=err_resp):
            with pytest.raises(BakongProviderError):
                BakongOpenAPIProvider.check_transaction_by_md5("md5-1")

    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_payment_rejects_refresh_token_as_bearer(self, mock_summary, api_client):
        import jwt
        from django.conf import settings

        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-20261205-REFJWT",
            "user_id": 77,
            "guest_access_token": "tok-refjwt",
            "total_usd": "15.00",
            "total_khr": 61500,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-20261205-REFJWT",
            payment_method="KHQR",
            amount_usd=Decimal("15.00"),
            status="PENDING",
        )
        secret = getattr(settings, "JWT_SECRET_KEY", settings.SECRET_KEY)
        refresh_token = jwt.encode(
            {"user_id": 77, "is_staff": True, "token_type": "refresh"},
            secret,
            algorithm="HS256",
        )
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh_token}")
        resp = api_client.get(f"/api/v1/payments/{payment.id}/status/")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_khqr_refresh_fails_closed_when_order_reservation_unavailable(self, monkeypatch, api_client):
        from apps.payments.client import OrderServiceClient

        payment = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-REF-409",
            payment_method="KHQR",
            amount_usd=Decimal("40.00"),
            amount_khr=164000,
            status="EXPIRED",
        )
        monkeypatch.setattr(
            OrderServiceClient,
            "get_order_summary",
            classmethod(lambda cls, oid: {"id": oid, "status": "PENDING", "payment_status": "UNPAID", "guest_access_token": "tok-1"}),
        )
        monkeypatch.setattr(
            OrderServiceClient,
            "extend_order_reservation",
            classmethod(lambda cls, oid, ttl_minutes=15: (False, "STOCK_UNAVAILABLE")),
            raising=False,
        )
        resp = api_client.post(f"/api/v1/payments/{payment.id}/refresh/", HTTP_X_ORDER_TOKEN="tok-1")
        assert resp.status_code == status.HTTP_409_CONFLICT

    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=False)
    @patch('apps.payments.client.OrderServiceClient.get_order_summary')
    def test_demo_verify_rejects_expired_khqr_payment(self, mock_summary, mock_configured, api_client):
        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-EXP-DEMO",
            "user_id": None,
            "guest_access_token": "tok-exp",
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-EXP-DEMO",
            payment_method="KHQR",
            amount_usd=Decimal("25.00"),
            status="PENDING",
            expires_at=timezone.now() - datetime.timedelta(minutes=5),
        )
        with override_settings(DEBUG=True):
            resp = api_client.post(f"/api/v1/payments/{payment.id}/verify/", HTTP_X_ORDER_TOKEN="tok-exp")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "PAYMENT_EXPIRED"

    def test_bakong_provider_raises_on_401_unauthorized(self, monkeypatch):
        from apps.payments.providers import BakongOpenAPIProvider, BakongProviderError

        class FakeResp:
            status_code = 401
            def json(self):
                return {"responseCode": 1, "responseMessage": "Unauthorized"}

        monkeypatch.setenv("BAKONG_API_TOKEN", "expired-token")
        monkeypatch.setattr("apps.payments.providers.requests.post", lambda *a, **kw: FakeResp())
        with pytest.raises(BakongProviderError):
            BakongOpenAPIProvider.check_transaction_by_md5("abc123")

    def test_internal_refund_transitions_completed_payment_to_refunded_idempotently(self, api_client):
        order_uuid = uuid.uuid4()
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-REFUND-1",
            payment_method="KHQR",
            amount_usd=Decimal("55.00"),
            amount_khr=225500,
            status="COMPLETED",
            paid_at=timezone.now(),
        )
        headers = {"HTTP_X_INTERNAL_SERVICE_KEY": "ec-internal-shared-secret-key-2026"}
        res1 = api_client.post(
            f"/internal/payments/order/{order_uuid}/refund/",
            {"reason": "RMA-001"},
            format="json",
            **headers,
        )
        assert res1.status_code == status.HTTP_200_OK
        payment.refresh_from_db()
        assert payment.status == "REFUNDED"
        assert payment.refunded_amount_usd == Decimal("55.00")
        assert payment.refund_reference == "RMA-001"
        assert payment.refunded_at is not None
        assert payment.transactions.filter(action="REFUND_COMPLETED").exists()

        # Idempotent retry returns 200 without duplicating transaction
        res2 = api_client.post(
            f"/internal/payments/order/{order_uuid}/refund/",
            {"reason": "RMA-001"},
            format="json",
            **headers,
        )
        assert res2.status_code == status.HTTP_200_OK
        assert payment.transactions.filter(action="REFUND_COMPLETED").count() == 1

    def test_internal_refund_rejects_pending_or_unpaid_payment(self, api_client):
        order_uuid = uuid.uuid4()
        Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-PENDING-REF",
            payment_method="KHQR",
            amount_usd=Decimal("30.00"),
            status="PENDING",
        )
        resp = api_client.post(
            f"/internal/payments/order/{order_uuid}/refund/",
            {"reason": "Cancel"},
            format="json",
            HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "PAYMENT_NOT_REFUNDABLE"

    def test_internal_refund_requires_internal_service_key(self, api_client):
        order_uuid = uuid.uuid4()
        resp = api_client.post(
            f"/internal/payments/order/{order_uuid}/refund/",
            {"reason": "Unauthorized"},
            format="json",
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    def test_payment_create_extends_reservation_before_rotating_expired_khqr(
        self, mock_summary, api_client
    ):
        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-CREATE-EXT-1",
            "user_id": None,
            "guest_access_token": "tok-create-ext",
            "total_usd": "30.00",
            "total_khr": 123000,
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        initial_payload = "00020101021229180014clothes@abaa5999old"
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-CREATE-EXT-1",
            payment_method="KHQR",
            amount_usd=Decimal("30.00"),
            amount_khr=123000,
            status="EXPIRED",
            khqr_payload=initial_payload,
            khqr_md5="old-md5-create-ext",
            expires_at=timezone.now() - datetime.timedelta(minutes=5),
        )

        # 1. When stock reservation cannot be extended/re-reserved -> 409 STOCK_UNAVAILABLE, no QR rotation
        with patch(
            'apps.payments.views.OrderServiceClient.extend_order_reservation',
            return_value=(False, "STOCK_UNAVAILABLE"),
        ):
            fail_res = api_client.post(
                "/api/v1/payments/",
                {"order_id": str(order_uuid), "payment_method": "KHQR", "amount_usd": "30.00"},
                format="json",
                HTTP_X_ORDER_TOKEN="tok-create-ext",
            )
        assert fail_res.status_code == status.HTTP_409_CONFLICT
        assert fail_res.json()["error"]["code"] == "STOCK_UNAVAILABLE"
        payment.refresh_from_db()
        assert payment.status == "EXPIRED"
        assert payment.khqr_payload == initial_payload

        # 2. When extension succeeds -> 200 PENDING with rotated QR and future expires_at
        with patch(
            'apps.payments.views.OrderServiceClient.extend_order_reservation',
            return_value=(True, "OK"),
        ) as mock_extend:
            ok_res = api_client.post(
                "/api/v1/payments/",
                {"order_id": str(order_uuid), "payment_method": "KHQR", "amount_usd": "30.00"},
                format="json",
                HTTP_X_ORDER_TOKEN="tok-create-ext",
            )
        assert ok_res.status_code == status.HTTP_200_OK
        mock_extend.assert_called_once()
        data = ok_res.json()
        assert data["status"] == "PENDING"
        assert data["is_expired"] is False
        assert data["khqr_payload"] != initial_payload

    def test_bakong_provider_error_classification_precision_and_account_match(self, monkeypatch):
        from apps.payments.providers import BakongOpenAPIProvider, BakongProviderError

        monkeypatch.setenv("BAKONG_API_TOKEN", "live-test-token")  # gitleaks:allow
        monkeypatch.setenv("BAKONG_API_URL", "https://api-bakong.nbc.gov.kh/v1/")

        # 401 + errorCode 6 -> BAKONG_AUTH_ERROR
        r401 = Mock(status_code=401)
        r401.json.return_value = {"responseCode": 1, "errorCode": 6, "responseMessage": "Unauthorized"}
        with patch("apps.payments.providers.requests.post", return_value=r401):
            with pytest.raises(BakongProviderError) as exc_info:
                BakongOpenAPIProvider.check_transaction_by_md5("md5-401")
            assert exc_info.value.code == "BAKONG_AUTH_ERROR"
            assert exc_info.value.error_code == 6

        # HTTP 200 with errorCode 6 -> BAKONG_AUTH_ERROR
        r200_auth = Mock(status_code=200)
        r200_auth.json.return_value = {"responseCode": 1, "errorCode": 6, "responseMessage": "Token expired"}
        with patch("apps.payments.providers.requests.post", return_value=r200_auth):
            with pytest.raises(BakongProviderError) as exc_info:
                BakongOpenAPIProvider.check_transaction_by_md5("md5-200-auth")
            assert exc_info.value.code == "BAKONG_AUTH_ERROR"

        # 403 -> BAKONG_FORBIDDEN, 429 -> BAKONG_RATE_LIMITED
        for http_code, expected_code in ((403, "BAKONG_FORBIDDEN"), (429, "BAKONG_RATE_LIMITED")):
            resp = Mock(status_code=http_code)
            resp.json.return_value = {"responseCode": 1, "responseMessage": "Blocked"}
            with patch("apps.payments.providers.requests.post", return_value=resp):
                with pytest.raises(BakongProviderError) as exc_info:
                    BakongOpenAPIProvider.check_transaction_by_md5("md5-err")
                assert exc_info.value.code == expected_code

        # $0.01 exact amount check: 0.01 passes, 0.02 and 0.00 fail
        for paid_amt, should_pass in ((0.01, True), (0.02, False), (0.00, False)):
            amt_resp = Mock(status_code=200)
            amt_resp.json.return_value = {
                "responseCode": 0,
                "data": {"hash": "tx-cent", "amount": paid_amt, "currency": "USD"},
            }
            with patch("apps.payments.providers.requests.post", return_value=amt_resp):
                res = BakongOpenAPIProvider.check_transaction_by_md5(
                    "md5-cent", expected_amount=Decimal("0.01"), expected_currency="USD"
                )
                assert res.paid is should_pass

        # toAccountId check: mismatch fails, case-insensitive match passes
        mismatch_acct = Mock(status_code=200)
        mismatch_acct.json.return_value = {
            "responseCode": 0,
            "data": {"hash": "tx-acct-bad", "amount": 10.0, "currency": "USD", "toAccountId": "other@bkrt"},
        }
        with patch("apps.payments.providers.requests.post", return_value=mismatch_acct):
            res_bad = BakongOpenAPIProvider.check_transaction_by_md5(
                "md5-acct", expected_amount=Decimal("10.00"), expected_account_id="bun_sengtri@bkrt"
            )
            assert res_bad.paid is False

        match_acct = Mock(status_code=200)
        match_acct.json.return_value = {
            "responseCode": 0,
            "data": {"hash": "tx-acct-ok", "amount": 10.0, "currency": "USD", "toAccountId": "BUN_SENGTRI@BKRT"},
        }
        with patch("apps.payments.providers.requests.post", return_value=match_acct):
            res_ok = BakongOpenAPIProvider.check_transaction_by_md5(
                "md5-acct", expected_amount=Decimal("10.00"), expected_account_id="bun_sengtri@bkrt"
            )
            assert res_ok.paid is True

    def test_bakong_inspect_token_status_and_check_bakong_token_command(self, monkeypatch, api_client):
        import base64
        import json
        from io import StringIO
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from apps.payments.providers import BakongCheckResult, BakongOpenAPIProvider, BakongProviderError

        def _make_jwt(exp_ts: int | None) -> str:
            hdr = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').decode().rstrip("=")
            body_dict = {"sub": "bakong-user"}
            if exp_ts is not None:
                body_dict["exp"] = exp_ts
            pld = base64.urlsafe_b64encode(json.dumps(body_dict).encode()).decode().rstrip("=")
            return f"{hdr}.{pld}.sigpart"

        monkeypatch.delenv("BAKONG_API_TOKEN", raising=False)
        with override_settings(BAKONG_API_TOKEN=""):
            assert BakongOpenAPIProvider.inspect_token_status()["status"] == "not_configured"
            assert api_client.get("/health/").json()["bakong_token"] == "not_configured"

        monkeypatch.setenv("BAKONG_API_TOKEN", "bad-token-23-chars-here")  # gitleaks:allow
        assert BakongOpenAPIProvider.inspect_token_status()["status"] == "invalid_format"
        with pytest.raises(CommandError):
            call_command("check_bakong_token")

        expired_jwt = _make_jwt(int((timezone.now() - datetime.timedelta(days=1)).timestamp()))
        monkeypatch.setenv("BAKONG_API_TOKEN", expired_jwt)
        assert BakongOpenAPIProvider.inspect_token_status()["status"] == "expired"
        with pytest.raises(CommandError):
            call_command("check_bakong_token")

        soon_jwt = _make_jwt(int((timezone.now() + datetime.timedelta(days=3)).timestamp()))
        monkeypatch.setenv("BAKONG_API_TOKEN", soon_jwt)
        soon_info = BakongOpenAPIProvider.inspect_token_status()
        assert soon_info["status"] == "expiring_soon"
        assert soon_info["days_remaining"] in (2, 3)

        valid_jwt = _make_jwt(int((timezone.now() + datetime.timedelta(days=60)).timestamp()))
        monkeypatch.setenv("BAKONG_API_TOKEN", valid_jwt)
        assert BakongOpenAPIProvider.inspect_token_status()["status"] == "valid"
        assert api_client.get("/health/").json()["bakong_token"] == "valid"

        out = StringIO()
        with patch.object(BakongOpenAPIProvider, "check_transaction_by_md5", return_value=BakongCheckResult(paid=False)):
            call_command("check_bakong_token", "--probe", stdout=out)
        output_text = out.getvalue()
        assert "status=valid" in output_text
        assert valid_jwt not in output_text

        with patch.object(
            BakongOpenAPIProvider,
            "check_transaction_by_md5",
            side_effect=BakongProviderError("Unauthorized", code="BAKONG_AUTH_ERROR"),
        ):
            with pytest.raises(CommandError, match="BAKONG_AUTH_ERROR"):
                call_command("check_bakong_token", "--probe")

    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    @patch('apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5')
    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=True)
    def test_status_poll_exposes_provider_auth_error_diagnostics(
        self, mock_configured, mock_check, mock_summary, api_client
    ):
        from apps.payments.providers import BakongProviderError

        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-DIAG-401",
            "user_id": None,
            "guest_access_token": "tok-diag",
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-DIAG-401",
            payment_method="KHQR",
            amount_usd=Decimal("10.00"),
            status="PENDING",
            khqr_md5="md5-diag-401",
            expires_at=timezone.now() + datetime.timedelta(minutes=5),
        )
        mock_check.side_effect = BakongProviderError("HTTP 401", code="BAKONG_AUTH_ERROR", http_status=401, error_code=6)

        res = api_client.get(f"/api/v1/payments/{payment.id}/status/", HTTP_X_ORDER_TOKEN="tok-diag")
        assert res.status_code == status.HTTP_200_OK
        body = res.json()
        assert body["status"] == "PENDING"
        assert body["verification_state"] == "provider_auth_error"
        assert body["verification_message"] != ""
        assert "merchant_name" in body

    @patch('apps.payments.views.OrderServiceClient.notify_order_paid', return_value=True)
    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    @patch('apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5')
    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=True)
    def test_status_poll_checks_bakong_once_before_expiring_past_deadline(
        self, mock_configured, mock_check, mock_summary, mock_notify, api_client
    ):
        from apps.payments.providers import BakongCheckResult

        order_uuid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(order_uuid),
            "order_number": "CLO-FINAL-CHK",
            "user_id": None,
            "guest_access_token": "tok-final",
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        payment = Payment.objects.create(
            order_id=order_uuid,
            order_number="CLO-FINAL-CHK",
            payment_method="KHQR",
            amount_usd=Decimal("0.01"),
            status="PENDING",
            khqr_md5="md5-final-chk",
            expires_at=timezone.now() - datetime.timedelta(seconds=5),
            last_checked_at=timezone.now(),
        )
        mock_check.return_value = BakongCheckResult(
            paid=True,
            provider_reference="bakong-last-sec-tx",
            raw_response={"responseCode": 0, "data": {"hash": "bakong-last-sec-tx", "amount": 0.01, "currency": "USD"}},
        )

        res = api_client.get(f"/api/v1/payments/{payment.id}/status/", HTTP_X_ORDER_TOKEN="tok-final")
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["status"] == "COMPLETED"
        assert res.json()["verification_state"] == "ok"
        mock_check.assert_called_once()
        mock_notify.assert_called_once_with(order_id=str(order_uuid), payment_id=str(payment.id))

    @patch('apps.payments.views.OrderServiceClient.notify_order_paid', return_value=True)
    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    @patch('apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5')
    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=True)
    def test_live_verify_handles_expired_paid_cancelled_and_unpaid_cases(
        self, mock_configured, mock_check, mock_summary, mock_notify, api_client
    ):
        from apps.payments.providers import BakongCheckResult

        # 1. Expired payment that WAS paid on Bakong while order is still open -> settles 200 COMPLETED
        ord_open = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(ord_open),
            "order_number": "CLO-EXP-PAID",
            "user_id": None,
            "guest_access_token": "tok-exp-paid",
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        p_paid = Payment.objects.create(
            order_id=ord_open,
            order_number="CLO-EXP-PAID",
            payment_method="KHQR",
            amount_usd=Decimal("0.01"),
            status="EXPIRED",
            khqr_md5="md5-exp-paid",
            expires_at=timezone.now() - datetime.timedelta(minutes=3),
        )
        mock_check.return_value = BakongCheckResult(
            paid=True,
            provider_reference="bakong-late-tx",
            raw_response={"responseCode": 0, "data": {"hash": "bakong-late-tx"}},
        )
        r_paid = api_client.post(f"/api/v1/payments/{p_paid.id}/verify/", HTTP_X_ORDER_TOKEN="tok-exp-paid")
        assert r_paid.status_code == status.HTTP_200_OK
        p_paid.refresh_from_db()
        assert p_paid.status == "COMPLETED"

        # 2. Expired payment paid on Bakong AFTER order was cancelled -> 409 ORDER_CANCELLED_BUT_PAID
        ord_canc = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(ord_canc),
            "order_number": "CLO-EXP-CANC",
            "user_id": None,
            "guest_access_token": "tok-exp-canc",
            "payment_status": "UNPAID",
            "status": "CANCELLED",
        }
        p_canc = Payment.objects.create(
            order_id=ord_canc,
            order_number="CLO-EXP-CANC",
            payment_method="KHQR",
            amount_usd=Decimal("12.00"),
            status="EXPIRED",
            khqr_md5="md5-exp-canc",
            expires_at=timezone.now() - datetime.timedelta(minutes=3),
        )
        r_canc = api_client.post(f"/api/v1/payments/{p_canc.id}/verify/", HTTP_X_ORDER_TOKEN="tok-exp-canc")
        assert r_canc.status_code == status.HTTP_409_CONFLICT
        assert r_canc.json()["error"]["code"] == "ORDER_CANCELLED_BUT_PAID"
        assert p_canc.transactions.filter(action="BAKONG_PAID_AFTER_CANCEL").exists()

        # 3. Expired payment still unpaid on Bakong -> 400 PAYMENT_EXPIRED
        ord_unpaid = uuid.uuid4()
        mock_summary.return_value = {
            "id": str(ord_unpaid),
            "order_number": "CLO-EXP-UNPAID",
            "user_id": None,
            "guest_access_token": "tok-exp-unpaid",
            "payment_status": "UNPAID",
            "status": "PENDING",
        }
        p_unpaid = Payment.objects.create(
            order_id=ord_unpaid,
            order_number="CLO-EXP-UNPAID",
            payment_method="KHQR",
            amount_usd=Decimal("15.00"),
            status="PENDING",
            khqr_md5="md5-exp-unpaid",
            expires_at=timezone.now() - datetime.timedelta(minutes=3),
        )
        mock_check.return_value = BakongCheckResult(paid=False, raw_response={"responseCode": 1})
        r_unpaid = api_client.post(f"/api/v1/payments/{p_unpaid.id}/verify/", HTTP_X_ORDER_TOKEN="tok-exp-unpaid")
        assert r_unpaid.status_code == status.HTTP_400_BAD_REQUEST
        assert r_unpaid.json()["error"]["code"] == "PAYMENT_EXPIRED"

    @patch('apps.payments.management.commands.reconcile_khqr_payments.OrderServiceClient.notify_order_paid', None)
    @patch('apps.payments.management.commands.reconcile_khqr_payments.OrderServiceClient.get_order_summary')
    @patch('apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5')
    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=True)
    def test_reconcile_khqr_payments_settles_expires_and_short_circuits_on_auth_error(
        self, mock_configured, mock_check, mock_summary, api_client
    ):
        from io import StringIO
        from django.core.management import call_command
        from apps.payments.providers import BakongCheckResult, BakongProviderError

        now = timezone.now()
        p_pending_paid = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-REC-1",
            payment_method="KHQR",
            amount_usd=Decimal("0.01"),
            status="PENDING",
            khqr_md5="md5-rec-1",
            expires_at=now + datetime.timedelta(minutes=10),
        )
        p_grace_paid = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-REC-2",
            payment_method="KHQR",
            amount_usd=Decimal("0.01"),
            status="EXPIRED",
            khqr_md5="md5-rec-2",
            expires_at=now - datetime.timedelta(minutes=5),
        )
        p_overdue_unpaid = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-REC-3",
            payment_method="KHQR",
            amount_usd=Decimal("10.00"),
            status="PENDING",
            khqr_md5="md5-rec-3",
            expires_at=now - datetime.timedelta(minutes=2),
        )
        mock_summary.side_effect = lambda oid: {"id": oid, "status": "PENDING", "payment_status": "UNPAID"}

        def _check_side_effect(md5_hash, **kwargs):
            if md5_hash in ("md5-rec-1", "md5-rec-2"):
                return BakongCheckResult(paid=True, provider_reference=f"tx-{md5_hash}", raw_response={"responseCode": 0})
            return BakongCheckResult(paid=False, raw_response={"responseCode": 1})

        mock_check.side_effect = _check_side_effect

        out = StringIO()
        with patch('apps.payments.views.OrderServiceClient.notify_order_paid', return_value=True):
            call_command("reconcile_khqr_payments", "--grace-minutes", "15", stdout=out)

        p_pending_paid.refresh_from_db()
        p_grace_paid.refresh_from_db()
        p_overdue_unpaid.refresh_from_db()
        assert p_pending_paid.status == "COMPLETED"
        assert p_grace_paid.status == "COMPLETED"
        assert p_overdue_unpaid.status == "EXPIRED"
        assert "3 checked, 2 settled, 1 expired, 0 errors." in out.getvalue()

        # Short-circuit immediately on BAKONG_AUTH_ERROR
        for i in range(2):
            Payment.objects.create(
                order_id=uuid.uuid4(),
                order_number=f"CLO-REC-AUTH-{i}",
                payment_method="KHQR",
                amount_usd=Decimal("5.00"),
                status="PENDING",
                khqr_md5=f"md5-auth-{i}",
                expires_at=now + datetime.timedelta(minutes=10),
            )
        mock_check.reset_mock()
        mock_check.side_effect = BakongProviderError("Unauthorized", code="BAKONG_AUTH_ERROR")
        err_out = StringIO()
        call_command("reconcile_khqr_payments", stderr=err_out)
        assert mock_check.call_count == 1
        assert "BAKONG_AUTH_ERROR" in err_out.getvalue()

    def test_bakong_token_resolution_prefers_valid_jwt_including_access_token_fallback(self, monkeypatch):
        import base64
        import json
        from apps.payments.providers import BakongOpenAPIProvider

        def _jwt(sub: str) -> str:
            hdr = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').decode().rstrip("=")
            exp_ts = int((timezone.now() + datetime.timedelta(days=30)).timestamp())
            pld = base64.urlsafe_b64encode(json.dumps({"sub": sub, "exp": exp_ts}).encode()).decode().rstrip("=")
            return f"{hdr}.{pld}.sigpart"

        jwt_access = _jwt("access-fallback")
        jwt_api = _jwt("primary-api")

        monkeypatch.setenv("BAKONG_API_TOKEN", "bad-placeholder-23-chrs")  # gitleaks:allow
        monkeypatch.setenv("BAKONG_ACCESS_TOKEN", jwt_access)
        info = BakongOpenAPIProvider.inspect_token_status()
        assert BakongOpenAPIProvider._token() == jwt_access
        assert info["status"] == "valid"
        assert info["source"] == "BAKONG_ACCESS_TOKEN"

        monkeypatch.setenv("BAKONG_API_TOKEN", jwt_api)
        info2 = BakongOpenAPIProvider.inspect_token_status()
        assert BakongOpenAPIProvider._token() == jwt_api
        assert info2["source"] == "BAKONG_API_TOKEN"

    @patch('apps.payments.management.commands.reconcile_khqr_payments.OrderServiceClient.get_order_summary')
    @patch('apps.payments.providers.BakongOpenAPIProvider.check_transaction_by_md5')
    @patch('apps.payments.providers.BakongOpenAPIProvider.is_configured', return_value=True)
    def test_reconcile_khqr_re_reserves_expired_stock_or_logs_stock_unavailable(
        self, mock_configured, mock_check, mock_summary
    ):
        from io import StringIO
        from django.core.management import call_command
        from apps.payments.providers import BakongCheckResult

        now = timezone.now()
        p_ok = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-RERESERVE-OK",
            payment_method="KHQR",
            amount_usd=Decimal("0.01"),
            status="PENDING",
            khqr_md5="md5-rereserve-ok",
            expires_at=now - datetime.timedelta(minutes=10),
        )
        p_oos = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-RERESERVE-OOS",
            payment_method="KHQR",
            amount_usd=Decimal("0.01"),
            status="EXPIRED",
            khqr_md5="md5-rereserve-oos",
            expires_at=now - datetime.timedelta(minutes=10),
        )
        mock_summary.side_effect = lambda oid: {"id": oid, "status": "PENDING", "payment_status": "UNPAID"}
        mock_check.side_effect = lambda md5, **kw: BakongCheckResult(
            paid=True, provider_reference=f"tx-{md5}", raw_response={"responseCode": 0}
        )

        notify_attempts = {"ok": 0}

        def _notify_side_effect(order_id, payment_id=''):
            if order_id == str(p_ok.order_id):
                notify_attempts["ok"] += 1
                return notify_attempts["ok"] >= 2
            return False

        def _extend_side_effect(order_id, ttl_minutes=15):
            if order_id == str(p_ok.order_id):
                return True, "OK"
            return False, "STOCK_UNAVAILABLE"

        out = StringIO()
        with (
            patch('apps.payments.views.OrderServiceClient.notify_order_paid', side_effect=_notify_side_effect),
            patch('apps.payments.views.OrderServiceClient.extend_order_reservation', side_effect=_extend_side_effect),
        ):
            call_command("reconcile_khqr_payments", "--grace-minutes", "60", stdout=out)

        p_ok.refresh_from_db()
        p_oos.refresh_from_db()
        assert p_ok.status == "COMPLETED"
        assert p_oos.status == "EXPIRED"
        assert p_oos.transactions.filter(action="BAKONG_PAID_STOCK_UNAVAILABLE").exists()
        assert "2 checked, 1 settled, 0 expired, 1 errors." in out.getvalue()

    @patch('apps.payments.views.OrderServiceClient.get_order_summary')
    def test_bakong_http200_error_code_17_rate_limit_and_reconciler_quota_guards(
        self, mock_summary, monkeypatch, api_client
    ):
        from io import StringIO
        from django.core.management import call_command
        from apps.payments.providers import BakongCheckResult, BakongOpenAPIProvider, BakongProviderError

        monkeypatch.setenv("BAKONG_API_TOKEN", "live-test-token")  # gitleaks:allow
        r200_limit = Mock(status_code=200)
        r200_limit.json.return_value = {
            "responseCode": 1,
            "responseMessage": "Daily request limit of 100 exceeded. Please try again tomorrow.",
            "errorCode": 17,
            "data": None,
        }
        with patch("apps.payments.providers.requests.post", return_value=r200_limit):
            with pytest.raises(BakongProviderError) as exc_info:
                BakongOpenAPIProvider.check_transaction_by_md5("md5-limit-17")
            assert exc_info.value.code == "BAKONG_RATE_LIMITED"
            assert exc_info.value.error_code == 17

            ord_id = uuid.uuid4()
            mock_summary.return_value = {
                "id": str(ord_id),
                "order_number": "CLO-RL-17",
                "user_id": None,
                "guest_access_token": "tok-rl-17",
                "payment_status": "UNPAID",
                "status": "PENDING",
            }
            p_status = Payment.objects.create(
                order_id=ord_id,
                order_number="CLO-RL-17",
                payment_method="KHQR",
                amount_usd=Decimal("5.00"),
                status="PENDING",
                khqr_md5="md5-limit-17",
                expires_at=timezone.now() + datetime.timedelta(minutes=10),
            )
            res = api_client.get(f"/api/v1/payments/{p_status.id}/status/", HTTP_X_ORDER_TOKEN="tok-rl-17")
            assert res.status_code == status.HTTP_200_OK
            assert res.json()["verification_state"] == "provider_rate_limited"

        now = timezone.now()
        # Stale pending (>120 min old) and already-checked-after-expiry should be skipped
        p_stale = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-STALE-OLD",
            payment_method="KHQR",
            amount_usd=Decimal("10.00"),
            status="PENDING",
            khqr_md5="md5-stale-old",
            expires_at=now + datetime.timedelta(minutes=5),
        )
        Payment.objects.filter(id=p_stale.id).update(created_at=now - datetime.timedelta(minutes=180))
        Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-EXP-CHECKED",
            payment_method="KHQR",
            amount_usd=Decimal("10.00"),
            status="EXPIRED",
            khqr_md5="md5-exp-checked",
            expires_at=now - datetime.timedelta(minutes=5),
            last_checked_at=now - datetime.timedelta(minutes=1),
        )
        p_recent_1 = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-RECENT-1",
            payment_method="KHQR",
            amount_usd=Decimal("5.00"),
            status="PENDING",
            khqr_md5="md5-recent-1",
            expires_at=now + datetime.timedelta(minutes=10),
        )
        p_recent_2 = Payment.objects.create(
            order_id=uuid.uuid4(),
            order_number="CLO-RECENT-2",
            payment_method="KHQR",
            amount_usd=Decimal("5.00"),
            status="PENDING",
            khqr_md5="md5-recent-2",
            expires_at=now + datetime.timedelta(minutes=10),
        )
        # Clear p_status's last_checked_at? Leave it set so p_status (<60s interval) is also skipped!
        with patch("apps.payments.providers.requests.post", return_value=r200_limit) as mock_post:
            err_buf = StringIO()
            call_command(
                "reconcile_khqr_payments",
                "--min-interval-seconds", "60",
                "--max-age-minutes", "120",
                "--grace-minutes", "15",
                stderr=err_buf,
            )
            # Early exit after first BAKONG_RATE_LIMITED hit on p_recent_1 (does not hit p_recent_2 or stale/expired-checked)
            assert mock_post.call_count == 1
            assert p_recent_1.khqr_md5 in mock_post.call_args[1]["json"]["md5"]
            assert p_recent_2.khqr_md5 != mock_post.call_args[1]["json"]["md5"]
            assert "BAKONG_RATE_LIMITED" in err_buf.getvalue()


