from decimal import Decimal
from unittest.mock import patch
import uuid
import pytest
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient
from apps.orders.models import ShippingMethod, Order

@pytest.fixture
def api_client():
    return APIClient()

@pytest.fixture
def shipping_method(db):
    return ShippingMethod.objects.create(
        code="phnom_penh_express",
        name="Phnom Penh Express (Same Day)",
        rate_usd=Decimal("2.50"),
        estimated_delivery_days="Same day"
    )

@pytest.mark.django_db
class TestOrderService:

    def test_health_check(self, api_client):
        response = api_client.get('/health/')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['service'] == 'order-service'
        assert data['status'] == 'healthy'
        assert data['database'] == 'healthy'

    def test_shipping_methods_list(self, api_client, shipping_method):
        response = api_client.get('/api/v1/orders/shipping-methods/')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) >= 1
        assert data[0]['code'] == "phnom_penh_express"

    def test_cart_workflow(self, api_client):
        # Set a session key header for guest cart persistence
        api_client.credentials(HTTP_X_SESSION_KEY="guest-session-uuid-12345")

        # 1. Add item to cart
        add_payload = {
            "variant_id": 41,
            "product_title": "Cotton Polo Shirt",
            "sku": "POLO-WHT-L",
            "size": "L",
            "color": "White",
            "unit_price": "25.00",
            "quantity": 2
        }
        res = api_client.post('/api/v1/cart/items/', add_payload, format='json')
        assert res.status_code == status.HTTP_201_CREATED
        cart_data = res.json()
        assert cart_data['total_items'] == 2
        assert Decimal(cart_data['subtotal']) == Decimal('50.00')
        item_id = cart_data['items'][0]['id']

        # 2. Update item quantity
        upd_res = api_client.patch(f'/api/v1/cart/items/{item_id}/', {'quantity': 3}, format='json')
        assert upd_res.status_code == status.HTTP_200_OK
        assert upd_res.json()['total_items'] == 3

        # 3. Get cart
        get_res = api_client.get('/api/v1/cart/')
        assert get_res.status_code == status.HTTP_200_OK
        assert get_res.json()['total_items'] == 3

        # 4. Delete item
        del_res = api_client.delete(f'/api/v1/cart/items/{item_id}/')
        assert del_res.status_code == status.HTTP_200_OK
        assert del_res.json()['total_items'] == 0

    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_checkout_success(self, mock_reserve, api_client, shipping_method):
        mock_reserve.return_value = {
            "id": "11111111-2222-3333-4444-555555555555",
            "status": "PENDING",
            "items": [{
                "variant_id": 10,
                "sku": "JEANS-BLU-32",
                "product_title": "Denim Jeans",
                "size": "32",
                "color": "Blue",
                "unit_price": "40.00",
                "quantity": 2,
            }],
        }

        payload = {
            "name": "Dara Chan",
            "email": "dara@example.com",
            "phone": "+85512345678",
            "city_province": "Phnom Penh",
            "khan_district": "Tuol Kouk",
            "street_address": "Street 289",
            "shipping_method": "phnom_penh_express",
            "payment_method": "KHQR",
            "items": [
                {
                    "variant_id": 10,
                    "quantity": 2,
                    "product_title": "Denim Jeans",
                    "sku": "JEANS-BLU-32",
                    "size": "32",
                    "color": "Blue",
                    "unit_price": "40.00"
                }
            ]
        }

        res = api_client.post('/api/v1/orders/checkout/', payload, format='json')
        assert res.status_code == status.HTTP_201_CREATED
        order_data = res.json()['order']
        assert order_data['customer_name'] == "Dara Chan"
        assert Decimal(order_data['subtotal']) == Decimal('80.00')
        # Cambodia VAT inclusive: subtotal $80 + shipping $2.50 + 0% tax ($0.00) = $82.50
        assert Decimal(order_data['tax']) == Decimal('0.00')
        assert Decimal(order_data['total_usd']) == Decimal('82.50')
        assert order_data['status'] == 'PENDING'
        assert order_data['payment_status'] == 'UNPAID'
        assert len(order_data['items']) == 1

        mock_reserve.assert_called_once()

    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_checkout_with_tax_rate_override(self, mock_reserve, api_client, shipping_method):
        mock_reserve.return_value = {
            "id": "11111111-2222-3333-4444-555555555555",
            "status": "PENDING",
            "items": [{
                "variant_id": 10,
                "sku": "JEANS-BLU-32",
                "product_title": "Denim Jeans",
                "size": "32",
                "color": "Blue",
                "unit_price": "40.00",
                "quantity": 2,
            }],
        }

        payload = {
            "name": "Tax Rate Customer",
            "email": "tax@example.com",
            "phone": "012334455",
            "city_province": "Phnom Penh",
            "street_address": "Street 2004",
            "shipping_method": "phnom_penh_express",
            "payment_method": "KHQR",
            "items": [
                {
                    "variant_id": 10,
                    "quantity": 2,
                    "product_title": "Denim Jeans",
                    "sku": "JEANS-BLU-32",
                    "size": "32",
                    "color": "Blue",
                    "unit_price": "40.00"
                }
            ]
        }

        with override_settings(DEFAULT_TAX_RATE=Decimal('0.10')):
            res = api_client.post('/api/v1/orders/checkout/', payload, format='json')
            assert res.status_code == status.HTTP_201_CREATED
            order_data = res.json()['order']
            assert Decimal(order_data['subtotal']) == Decimal('80.00')
            assert Decimal(order_data['tax']) == Decimal('8.00')
            assert Decimal(order_data['total_usd']) == Decimal('90.50')

    @patch('apps.orders.client.ProductServiceClient.release_stock')
    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_checkout_failure_triggers_reservation_release(self, mock_reserve, mock_release, api_client, shipping_method):
        mock_reserve.return_value = {
            "id": "99999999-8888-7777-6666-555555555555",
            "status": "PENDING",
            "items": [{
                "variant_id": 10,
                "sku": "JEANS-BLU-32",
                "product_title": "Denim Jeans",
                "size": "32",
                "color": "Blue",
                "unit_price": "19.99",
                "quantity": 1,
            }],
        }
        mock_release.return_value = True

        # Intentionally force order creation to fail by patching Order.objects.create
        with patch('apps.orders.models.Order.objects.create', side_effect=Exception("Database write error")):
            payload = {
                "name": "Fail Test",
                "email": "fail@example.com",
                "phone": "+85512345678",
                "city_province": "Phnom Penh",
                "street_address": "Street 1",
                "items": [{"variant_id": 10, "quantity": 1}]
            }
            with pytest.raises(Exception):
                api_client.post('/api/v1/orders/checkout/', payload, format='json')

            # Verify compensating transaction called to release reservation!
            mock_release.assert_called_once_with("99999999-8888-7777-6666-555555555555")

    @patch('apps.orders.client.NotificationServiceClient.send_order_confirmation')
    def test_internal_order_status_update(self, mock_notify, api_client, shipping_method):
        mock_notify.return_value = True
        order = Order.objects.create(
            order_number="CLO-20261121-STATUS",
            customer_name="Test Customer",
            customer_email="test@example.com",
            customer_phone="012345678",
            city_province="Phnom Penh",
            street_address="Street 100",
            shipping_method=shipping_method,
            subtotal=Decimal('50.00'),
            tax=Decimal('5.00'),
            total_usd=Decimal('55.00'),
            status='PENDING',
            payment_status='UNPAID'
        )

        update_payload = {
            "status": "PROCESSING",
            "payment_status": "PAID",
            "notes": "Bakong KHQR payment verified"
        }
        # Unauthenticated request without X-Internal-Service-Key is rejected
        unauth_res = api_client.patch(f'/internal/orders/{order.id}/status/', update_payload, format='json')
        assert unauth_res.status_code == status.HTTP_403_FORBIDDEN

        # Authenticated internal request with valid key succeeds
        res = api_client.patch(
            f'/internal/orders/{order.id}/status/',
            update_payload,
            format='json',
            HTTP_X_INTERNAL_SERVICE_KEY='ec-internal-shared-secret-key-2026'
        )
        assert res.status_code == status.HTTP_200_OK
        order.refresh_from_db()
        assert order.status == 'PROCESSING'
        assert order.payment_status == 'PAID'
        assert order.status_history.count() == 1

    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_checkout_ignores_tampered_client_unit_price(self, mock_reserve, api_client, shipping_method):
        mock_reserve.return_value = {
            "id": "11111111-2222-3333-4444-555555555556",
            "status": "PENDING",
            "items": [{
                "variant_id": 10,
                "sku": "JEANS-BLU-32",
                "product_title": "Denim Jeans",
                "size": "32",
                "color": "Blue",
                "unit_price": "40.00",
                "quantity": 2,
            }],
        }
        payload = {
            "name": "Price Tamper",
            "email": "tamper@example.com",
            "phone": "012345678",
            "city_province": "Phnom Penh",
            "street_address": "Street 10",
            "shipping_method": "phnom_penh_express",
            "payment_method": "KHQR",
            "items": [{
                "variant_id": 10,
                "quantity": 2,
                "unit_price": "0.01",
            }],
        }
        res = api_client.post('/api/v1/orders/checkout/', payload, format='json')
        assert res.status_code == status.HTTP_201_CREATED
        assert Decimal(res.json()['order']['subtotal']) == Decimal('80.00')
        assert Decimal(res.json()['order']['total_usd']) == Decimal('82.50')

    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_checkout_rejects_external_skip_reservation_header(self, mock_reserve, api_client, shipping_method):
        mock_reserve.return_value = {
            "id": "11111111-2222-3333-4444-555555555557",
            "status": "PENDING",
            "items": [{
                "variant_id": 10,
                "sku": "JEANS-BLU-32",
                "product_title": "Denim Jeans",
                "size": "32",
                "color": "Blue",
                "unit_price": "40.00",
                "quantity": 1,
            }],
        }
        payload = {
            "name": "Bypass Test",
            "email": "bypass@example.com",
            "phone": "012345678",
            "city_province": "Phnom Penh",
            "street_address": "Street 10",
            "shipping_method": "phnom_penh_express",
            "payment_method": "KHQR",
            "items": [{"variant_id": 10, "quantity": 1, "unit_price": "40.00"}],
        }
        res = api_client.post(
            '/api/v1/orders/checkout/',
            payload,
            format='json',
            HTTP_X_SKIP_STOCK_RESERVATION='true',
        )
        assert res.status_code == status.HTTP_201_CREATED
        mock_reserve.assert_called_once()

    @patch('apps.orders.client.ProductServiceClient.confirm_stock')
    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_cod_checkout_confirms_stock_reservation(self, mock_reserve, mock_confirm, api_client, shipping_method):
        res_id = "11111111-2222-3333-4444-555555555558"
        mock_reserve.return_value = {
            "id": res_id,
            "status": "PENDING",
            "items": [{
                "variant_id": 10,
                "sku": "JEANS-BLU-32",
                "product_title": "Denim Jeans",
                "size": "32",
                "color": "Blue",
                "unit_price": "40.00",
                "quantity": 1,
            }],
        }
        mock_confirm.return_value = True
        payload = {
            "name": "COD Customer",
            "email": "cod@example.com",
            "phone": "012345678",
            "city_province": "Phnom Penh",
            "street_address": "Street 10",
            "shipping_method": "phnom_penh_express",
            "payment_method": "COD",
            "items": [{"variant_id": 10, "quantity": 1, "unit_price": "40.00"}],
        }
        res = api_client.post('/api/v1/orders/checkout/', payload, format='json')
        assert res.status_code == status.HTTP_201_CREATED
        mock_confirm.assert_called_once_with(res_id)

    def test_cart_rejects_hardcoded_fallback_jwt_secret(self, api_client, shipping_method):
        import jwt
        Order.objects.create(
            order_number="CLO-20261129-JWT999",
            user_id=999,
            customer_name="User 999",
            customer_email="u999@example.com",
            customer_phone="012345678",
            city_province="Phnom Penh",
            street_address="Street 1",
            shipping_method=shipping_method,
            subtotal=Decimal("20.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("22.50"),
        )
        forged_token = jwt.encode(
            {"user_id": 999, "token_type": "access"},
            "shared-jwt-secret-key-change-in-production",
            algorithm="HS256",
        )
        with override_settings(JWT_SECRET_KEY="rotated-production-jwt-secret-32chars"):
            res = api_client.get('/api/v1/orders/', HTTP_AUTHORIZATION=f"Bearer {forged_token}")
            assert res.status_code == status.HTTP_200_OK
            results = res.json()['results'] if 'results' in res.json() else res.json()
            assert results == []

    def test_internal_order_summary_endpoint(self, api_client, shipping_method):
        order = Order.objects.create(
            order_number="CLO-20261129-SUM",
            user_id=77,
            customer_name="Summary Test",
            customer_email="sum@example.com",
            customer_phone="012345678",
            city_province="Phnom Penh",
            street_address="Street 1",
            shipping_method=shipping_method,
            subtotal=Decimal("50.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("52.50"),
        )
        unauth = api_client.get(f'/internal/orders/{order.id}/summary/')
        assert unauth.status_code == status.HTTP_403_FORBIDDEN

        auth = api_client.get(
            f'/internal/orders/{order.id}/summary/',
            HTTP_X_INTERNAL_SERVICE_KEY='ec-internal-shared-secret-key-2026',
        )
        assert auth.status_code == status.HTTP_200_OK
        assert auth.json()['order_number'] == "CLO-20261129-SUM"
        assert Decimal(auth.json()['total_usd']) == Decimal("52.50")
        assert auth.json()['user_id'] == 77

    def test_internal_status_update_rejects_cancelled_order(self, api_client, shipping_method):
        order = Order.objects.create(
            order_number="CLO-20261130-CANC",
            user_id=88,
            customer_name="Cancelled User",
            customer_email="canc@example.com",
            customer_phone="012345678",
            city_province="Phnom Penh",
            street_address="Street 1",
            shipping_method=shipping_method,
            subtotal=Decimal("50.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("52.50"),
            status='CANCELLED',
            payment_status='UNPAID',
        )
        res = api_client.patch(
            f'/internal/orders/{order.id}/status/',
            {"payment_status": "PAID", "status": "PROCESSING"},
            format='json',
            HTTP_X_INTERNAL_SERVICE_KEY='ec-internal-shared-secret-key-2026',
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    @patch('apps.orders.client.ProductServiceClient.confirm_stock')
    def test_internal_status_update_fails_when_stock_confirm_fails(self, mock_confirm, api_client, shipping_method):
        mock_confirm.return_value = False
        res_uuid = uuid.uuid4()
        order = Order.objects.create(
            order_number="CLO-20261130-FAILCONF",
            user_id=99,
            customer_name="Fail Confirm",
            customer_email="failconf@example.com",
            customer_phone="012345678",
            city_province="Phnom Penh",
            street_address="Street 1",
            shipping_method=shipping_method,
            stock_reservation_id=res_uuid,
            subtotal=Decimal("50.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("52.50"),
            status='PENDING',
            payment_status='UNPAID',
        )
        res = api_client.patch(
            f'/internal/orders/{order.id}/status/',
            {"payment_status": "PAID"},
            format='json',
            HTTP_X_INTERNAL_SERVICE_KEY='ec-internal-shared-secret-key-2026',
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        order.refresh_from_db()
        assert order.payment_status == 'UNPAID'
        assert not hasattr(order, 'shipment') or order.shipment is None

    @patch('apps.orders.client.ProductServiceClient.release_stock')
    @patch('apps.orders.client.ProductServiceClient.confirm_stock')
    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_checkout_cod_fails_when_confirm_stock_fails(self, mock_reserve, mock_confirm, mock_release, api_client, shipping_method):
        res_id = "11111111-2222-3333-4444-555555555559"
        mock_reserve.return_value = {
            "id": res_id,
            "status": "PENDING",
            "items": [{
                "variant_id": 10,
                "sku": "JEANS-BLU-32",
                "product_title": "Denim Jeans",
                "size": "32",
                "color": "Blue",
                "unit_price": "40.00",
                "quantity": 1,
            }],
        }
        mock_confirm.return_value = False
        payload = {
            "name": "COD Fail Customer",
            "email": "codfail@example.com",
            "phone": "012345678",
            "city_province": "Phnom Penh",
            "street_address": "Street 10",
            "shipping_method": "phnom_penh_express",
            "payment_method": "COD",
            "items": [{"variant_id": 10, "quantity": 1, "unit_price": "40.00"}],
        }
        res = api_client.post('/api/v1/orders/checkout/', payload, format='json')
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert res.data['error']['code'] == 'STOCK_CONFIRM_FAILED'
        mock_confirm.assert_called_once_with(res_id)
        mock_release.assert_called_once_with(res_id)
        assert not Order.objects.filter(customer_email="codfail@example.com").exists()

    @patch('apps.orders.client.NotificationServiceClient.notify_admin_new_order')
    @patch('apps.orders.client.ProductServiceClient.confirm_stock', return_value=True)
    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_cod_checkout_triggers_admin_new_order_notification(
        self, mock_reserve, mock_confirm, mock_notify, api_client, shipping_method
    ):
        mock_reserve.return_value = {
            "id": "22222222-2222-2222-2222-222222222222",
            "status": "PENDING",
            "items": [{
                "variant_id": 10,
                "sku": "LIN-M",
                "product_title": "Linen Tee",
                "size": "M",
                "color": "Sand",
                "unit_price": "25.00",
                "quantity": 1,
            }],
        }
        res = api_client.post(
            '/api/v1/orders/checkout/',
            {
                "name": "Dara",
                "email": "dara@example.com",
                "phone": "012345678",
                "city_province": "Phnom Penh",
                "street_address": "St 310",
                "shipping_method": "phnom_penh_express",
                "payment_method": "COD",
                "items": [{"variant_id": 10, "quantity": 1}],
            },
            format='json',
        )
        assert res.status_code == status.HTTP_201_CREATED
        mock_notify.assert_called_once()
        _, kwargs = mock_notify.call_args
        assert kwargs["payment_method"] == "COD"
        assert kwargs["event_type"] == "NEW_ORDER_COD"

    @patch('apps.orders.client.NotificationServiceClient.notify_admin_new_order')
    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    def test_khqr_checkout_triggers_admin_new_order_notification(
        self, mock_reserve, mock_notify, api_client, shipping_method
    ):
        mock_reserve.return_value = {
            "id": "33333333-3333-3333-3333-333333333333",
            "status": "PENDING",
            "items": [{
                "variant_id": 11,
                "sku": "COT-L",
                "product_title": "Cotton Shirt",
                "size": "L",
                "color": "White",
                "unit_price": "35.00",
                "quantity": 2,
            }],
        }
        res = api_client.post(
            '/api/v1/orders/checkout/',
            {
                "name": "Sophea",
                "email": "sophea@example.com",
                "phone": "098765432",
                "city_province": "Siem Reap",
                "street_address": "Wat Bo Rd",
                "shipping_method": "phnom_penh_express",
                "payment_method": "KHQR",
                "items": [{"variant_id": 11, "quantity": 2}],
            },
            format='json',
        )
        assert res.status_code == status.HTTP_201_CREATED
        mock_notify.assert_called_once()
        _, kwargs = mock_notify.call_args
        assert kwargs["payment_method"] == "KHQR"
        assert kwargs["event_type"] == "NEW_ORDER_PLACED"

    @patch('apps.orders.client.NotificationServiceClient.notify_admin_new_order')
    @patch('apps.orders.client.NotificationServiceClient.send_order_confirmation', return_value=True)
    def test_internal_paid_transition_triggers_admin_order_paid_notification(
        self, mock_customer_notify, mock_admin_notify, api_client, shipping_method
    ):
        order = Order.objects.create(
            order_number="CLO-20261205-PAID01",
            customer_name="Vireak",
            customer_email="vireak@example.com",
            customer_phone="012555666",
            city_province="Phnom Penh",
            street_address="St 63",
            shipping_method=shipping_method,
            subtotal=Decimal('40.00'),
            tax=Decimal('4.00'),
            total_usd=Decimal('44.00'),
            status='PENDING',
            payment_status='UNPAID',
        )
        res = api_client.patch(
            f'/internal/orders/{order.id}/status/',
            {"status": "PROCESSING", "payment_status": "PAID"},
            format='json',
            HTTP_X_INTERNAL_SERVICE_KEY='ec-internal-shared-secret-key-2026',  # gitleaks:allow
        )
        assert res.status_code == status.HTTP_200_OK
        mock_customer_notify.assert_called_once()
        mock_admin_notify.assert_called_once()
        _, kwargs = mock_admin_notify.call_args
        assert kwargs["payment_method"] == "KHQR"
        assert kwargs["event_type"] == "ORDER_PAID"

    def test_notify_admin_new_order_dispatches_inapp_and_telegram_with_idempotency(self, shipping_method):
        from apps.orders.client import NotificationServiceClient

        order = Order.objects.create(
            order_number="CLO-20261205-CL01",
            customer_name="Bopha",
            customer_email="bopha@example.com",
            customer_phone="012888999",
            city_province="Phnom Penh",
            street_address="St 51",
            shipping_method=shipping_method,
            subtotal=Decimal('60.00'),
            tax=Decimal('6.00'),
            total_usd=Decimal('66.00'),
            status='CONFIRMED',
            payment_status='UNPAID',
        )
        with patch('apps.orders.client.requests.post') as mock_post:
            mock_post.return_value.status_code = 201
            ok = NotificationServiceClient.notify_admin_new_order(
                order, payment_method="COD", event_type="NEW_ORDER_COD"
            )
        assert ok is True
        assert mock_post.call_count == 2
        sent_payloads = [call.kwargs["json"] for call in mock_post.call_args_list]
        channels = {p["channel"] for p in sent_payloads}
        assert channels == {"ADMIN_IN_APP", "TELEGRAM"}
        for payload in sent_payloads:
            assert payload["order_number"] == "CLO-20261205-CL01"
            assert payload["event_type"] == "NEW_ORDER_COD"
            assert str(order.id) in payload["idempotency_key"]
            assert payload["metadata"]["total_usd"] == "66.00"

    @patch('apps.orders.client.ProductServiceClient.reserve_stock')
    @patch('apps.orders.client.ProductServiceClient.extend_stock')
    def test_internal_extend_reservation_re_reserves_or_fails_closed(
        self, mock_extend, mock_reserve, api_client, shipping_method
    ):
        from apps.orders.models import OrderItem
        old_res_id = uuid.uuid4()
        new_res_id = str(uuid.uuid4())
        order = Order.objects.create(
            order_number="CLO-20261205-EXT",
            customer_name="Extend User",
            customer_email="ext@example.com",
            customer_phone="012777888",
            city_province="Phnom Penh",
            street_address="St 1",
            shipping_method=shipping_method,
            stock_reservation_id=old_res_id,
            subtotal=Decimal("30.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("30.00"),
            status="PENDING",
            payment_status="UNPAID",
        )
        OrderItem.objects.create(
            order=order,
            variant_id=10,
            product_title="Tee",
            sku="TEE-10",
            unit_price=Decimal("30.00"),
            quantity=1,
            line_total=Decimal("30.00"),
        )

        # 1. Existing reservation extended
        mock_extend.return_value = (True, 200)
        r1 = api_client.post(
            f"/internal/orders/{order.id}/extend-reservation/",
            {"ttl_minutes": 15},
            format="json",
            HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
        )
        assert r1.status_code == status.HTTP_200_OK

        # 2. Expired -> re-reserves and updates stock_reservation_id
        mock_extend.return_value = (False, 409)
        mock_reserve.return_value = {"id": new_res_id, "items": []}
        r2 = api_client.post(
            f"/internal/orders/{order.id}/extend-reservation/",
            {"ttl_minutes": 15},
            format="json",
            HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
        )
        assert r2.status_code == status.HTTP_200_OK
        order.refresh_from_db()
        assert str(order.stock_reservation_id) == new_res_id

        # 3. Expired + out of stock -> 409 STOCK_UNAVAILABLE
        from rest_framework.exceptions import ValidationError as DRFValidationError
        mock_reserve.side_effect = DRFValidationError("Insufficient stock")
        r3 = api_client.post(
            f"/internal/orders/{order.id}/extend-reservation/",
            {"ttl_minutes": 15},
            format="json",
            HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
        )
        assert r3.status_code == status.HTTP_409_CONFLICT
        assert r3.json()["error"]["code"] == "STOCK_UNAVAILABLE"

    @patch('apps.orders.client.ProductServiceClient.release_stock', return_value=True)
    def test_customer_self_cancel_pending_order_releases_stock_and_cancels_shipment(
        self, mock_release, api_client, shipping_method
    ):
        from apps.orders.fulfillment import FulfillmentService

        res_id = uuid.uuid4()
        order = Order.objects.create(
            order_number="CLO-SELF-CANCEL-1",
            customer_name="Dara",
            customer_email="dara@example.com",
            customer_phone="012111222",
            city_province="Phnom Penh",
            street_address="St 51",
            shipping_method=shipping_method,
            stock_reservation_id=res_id,
            subtotal=Decimal("50.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("50.00"),
            status="CONFIRMED",
            payment_status="UNPAID",
            payment_method="COD",
        )
        shipment = FulfillmentService.create_shipment_for_order(order)

        resp = api_client.post(
            f"/api/v1/orders/{order.order_number}/cancel/",
            {"reason": "Ordered wrong size"},
            format="json",
            HTTP_X_ORDER_TOKEN=order.guest_access_token,
        )
        assert resp.status_code == status.HTTP_200_OK
        order.refresh_from_db()
        shipment.refresh_from_db()
        assert order.status == "CANCELLED"
        assert shipment.status == "RETURNED"
        mock_release.assert_called_once_with(str(res_id), allow_restock_confirmed=True)

    def test_customer_self_cancel_blocked_after_shipped(self, api_client, shipping_method):
        order = Order.objects.create(
            order_number="CLO-SELF-SHIPPED-1",
            customer_name="Dara",
            customer_email="dara@example.com",
            customer_phone="012111222",
            city_province="Phnom Penh",
            street_address="St 51",
            shipping_method=shipping_method,
            subtotal=Decimal("50.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("50.00"),
            status="SHIPPED",
            payment_status="PAID",
        )
        resp = api_client.post(
            f"/api/v1/orders/{order.order_number}/cancel/",
            {"reason": "Too late"},
            format="json",
            HTTP_X_ORDER_TOKEN=order.guest_access_token,
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_customer_return_request_allowed_only_for_delivered_orders(self, api_client, shipping_method):
        processing_order = Order.objects.create(
            order_number="CLO-RMA-NOTDEL-1",
            customer_name="Nita",
            customer_email="nita@example.com",
            customer_phone="012222333",
            city_province="Phnom Penh",
            street_address="St 63",
            shipping_method=shipping_method,
            subtotal=Decimal("45.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("45.00"),
            status="PROCESSING",
            payment_status="PAID",
        )
        bad = api_client.post(
            f"/api/v1/orders/{processing_order.order_number}/returns/",
            {"reason": "Size issue"},
            format="json",
            HTTP_X_ORDER_TOKEN=processing_order.guest_access_token,
        )
        assert bad.status_code == status.HTTP_400_BAD_REQUEST

        delivered_order = Order.objects.create(
            order_number="CLO-RMA-DEL-1",
            customer_name="Nita",
            customer_email="nita@example.com",
            customer_phone="012222333",
            city_province="Phnom Penh",
            street_address="St 63",
            shipping_method=shipping_method,
            subtotal=Decimal("45.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("45.00"),
            status="DELIVERED",
            payment_status="PAID",
        )
        ok = api_client.post(
            f"/api/v1/orders/{delivered_order.order_number}/returns/",
            {"reason": "Size slightly small"},
            format="json",
            HTTP_X_ORDER_TOKEN=delivered_order.guest_access_token,
        )
        assert ok.status_code == status.HTTP_201_CREATED
        assert ok.json()["status"] == "REQUESTED"
        assert float(ok.json()["refund_amount_usd"]) == 45.0

