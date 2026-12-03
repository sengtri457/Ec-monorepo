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

