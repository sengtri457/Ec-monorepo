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

