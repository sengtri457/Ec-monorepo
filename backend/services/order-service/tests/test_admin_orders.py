import pytest
from unittest.mock import patch
from decimal import Decimal
from rest_framework import status
from rest_framework.test import APIClient
from apps.orders.models import Order, ShippingMethod

@pytest.fixture
def api_client():
    client = APIClient()
    client.credentials(HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026")
    return client

@pytest.fixture
def shipping_method():
    return ShippingMethod.objects.create(
        code="phnom_penh_express",
        name="Phnom Penh Express",
        rate_usd=Decimal("2.50")
    )

@pytest.mark.django_db
class TestAdminOrders:
    def test_admin_list_orders_and_filters(self, api_client, shipping_method):
        Order.objects.create(
            order_number="ORD-TEST-001",
            customer_name="Sophea Chan",
            customer_email="sophea@example.com",
            customer_phone="012889900",
            city_province="Phnom Penh",
            street_address="St 310",
            shipping_method=shipping_method,
            subtotal=Decimal("47.50"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("50.00"),
            status="PENDING",
            payment_status="PAID"
        )
        Order.objects.create(
            order_number="ORD-TEST-002",
            customer_name="Vireak Roth",
            customer_email="vireak@example.com",
            customer_phone="098554433",
            city_province="Siem Reap",
            street_address="St 07",
            shipping_method=shipping_method,
            subtotal=Decimal("72.50"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("75.00"),
            status="SHIPPED",
            payment_status="PAID"
        )

        # 1. All orders
        res = api_client.get('/api/v1/orders/admin/')
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["count"] == 2

        # 2. Filter by status
        res_pending = api_client.get('/api/v1/orders/admin/?status=PENDING')
        assert res_pending.status_code == status.HTTP_200_OK
        assert res_pending.json()["count"] == 1
        assert res_pending.json()["results"][0]["order_number"] == "ORD-TEST-001"

        # 3. Search by customer
        res_search = api_client.get('/api/v1/orders/admin/?search=Vireak')
        assert res_search.status_code == status.HTTP_200_OK
        assert res_search.json()["count"] == 1
        assert res_search.json()["results"][0]["order_number"] == "ORD-TEST-002"

    def test_admin_order_detail_and_status_update(self, api_client, shipping_method):
        order = Order.objects.create(
            order_number="ORD-TEST-003",
            customer_name="Dara Sok",
            customer_email="dara@example.com",
            customer_phone="012333444",
            city_province="Phnom Penh",
            street_address="St 271",
            shipping_method=shipping_method,
            subtotal=Decimal("58.00"),
            shipping_cost=Decimal("2.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("60.00"),
            status="PENDING",
            payment_status="UNPAID"
        )

        # Retrieve detail
        detail_res = api_client.get(f'/api/v1/orders/admin/{order.order_number}/')
        assert detail_res.status_code == status.HTTP_200_OK
        assert detail_res.json()["order_number"] == "ORD-TEST-003"

        # Update status to PROCESSING
        patch_res = api_client.patch(f'/api/v1/orders/admin/{order.order_number}/status/', {
            "status": "PROCESSING",
            "notes": "Verified and packed by warehouse staff"
        }, format='json')
        assert patch_res.status_code == status.HTTP_200_OK
        assert patch_res.json()["status"] == "PROCESSING"

        order.refresh_from_db()
        assert order.status == "PROCESSING"
        assert order.status_history.count() == 1
        assert order.status_history.first().to_status == "PROCESSING"

    def test_admin_dashboard_stats(self, api_client, shipping_method):
        Order.objects.create(
            order_number="ORD-TEST-STATS-1",
            customer_name="Test Customer",
            customer_email="tc@example.com",
            customer_phone="012111222",
            city_province="Phnom Penh",
            street_address="St 1",
            shipping_method=shipping_method,
            subtotal=Decimal("98.00"),
            shipping_cost=Decimal("2.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("100.00"),
            status="CONFIRMED",
            payment_status="PAID"
        )

        res = api_client.get('/api/v1/orders/admin/stats/')
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "total_revenue" in data
        assert "total_orders" in data
        assert "pending_fulfillment_count" in data
        assert data["total_revenue"] >= 100.0

    @patch('apps.orders.client.ProductServiceClient.release_stock')
    def test_admin_order_cancellation_triggers_stock_release(self, mock_release_stock, api_client, shipping_method):
        mock_release_stock.return_value = True
        reservation_id = "12345678-abcd-ef01-2345-6789abcdef01"

        order = Order.objects.create(
            order_number="ORD-TEST-CANCEL-1",
            customer_name="Cancel Test",
            customer_email="cancel@example.com",
            customer_phone="012999888",
            city_province="Phnom Penh",
            street_address="St 310",
            shipping_method=shipping_method,
            subtotal=Decimal("40.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("42.50"),
            status="PENDING",
            payment_status="UNPAID",
            stock_reservation_id=reservation_id
        )

        patch_res = api_client.patch(f'/api/v1/orders/admin/{order.order_number}/status/', {
            "status": "CANCELLED",
            "notes": "Cancelled by administrator upon customer request"
        }, format='json')
        assert patch_res.status_code == status.HTTP_200_OK
        assert patch_res.json()["status"] == "CANCELLED"

        mock_release_stock.assert_called_once_with(reservation_id, allow_restock_confirmed=True)

    @patch('apps.orders.client.NotificationServiceClient.send_order_confirmation')
    @patch('apps.orders.client.ProductServiceClient.confirm_stock')
    def test_admin_mark_paid_confirms_stock_and_notifies(
        self, mock_confirm_stock, mock_notify, api_client, shipping_method
    ):
        mock_confirm_stock.return_value = True
        mock_notify.return_value = True
        reservation_id = "12345678-abcd-ef01-2345-6789abcdef02"
        order = Order.objects.create(
            order_number="ORD-TEST-PAID-1",
            customer_name="Paid Test",
            customer_email="paid@example.com",
            customer_phone="012999777",
            city_province="Phnom Penh",
            street_address="St 310",
            shipping_method=shipping_method,
            subtotal=Decimal("40.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("42.50"),
            status="PENDING",
            payment_status="UNPAID",
            stock_reservation_id=reservation_id,
        )

        patch_res = api_client.patch(f'/api/v1/orders/admin/{order.order_number}/status/', {
            "payment_status": "PAID",
            "status": "PROCESSING",
        }, format='json')
        assert patch_res.status_code == status.HTTP_200_OK
        mock_confirm_stock.assert_called_once_with(reservation_id)
        mock_notify.assert_called_once()

    def test_admin_orders_invalid_pagination_returns_400(self, api_client):
        res = api_client.get('/api/v1/orders/admin/?limit=abc')
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_admin_rejects_updating_cancelled_order_status(self, api_client, shipping_method):
        order = Order.objects.create(
            order_number="ORD-TEST-CANCEL-1",
            customer_name="Cancelled Order",
            customer_email="cancel@example.com",
            customer_phone="012555666",
            city_province="Phnom Penh",
            street_address="St 310",
            shipping_method=shipping_method,
            subtotal=Decimal("40.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("42.50"),
            status="CANCELLED",
            payment_status="UNPAID",
        )
        res = api_client.patch(
            f'/api/v1/orders/admin/{order.order_number}/status/',
            {"status": "PROCESSING"},
            format='json',
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert res.data['error']['code'] == 'ORDER_ALREADY_CANCELLED'
        order.refresh_from_db()
        assert order.status == "CANCELLED"

    def test_admin_status_transition_syncs_delivery_shipment_and_timeline(self, api_client, shipping_method):
        from apps.orders.fulfillment import FulfillmentService

        order = Order.objects.create(
            order_number="ORD-TEST-SYNC-1",
            customer_name="Sync Customer",
            customer_email="sync@example.com",
            customer_phone="012555111",
            city_province="Phnom Penh",
            street_address="St 310",
            shipping_method=shipping_method,
            subtotal=Decimal("40.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("42.50"),
            status="PROCESSING",
            payment_status="PAID",
        )
        shipment = FulfillmentService.create_shipment_for_order(order)
        assert shipment.status == "PACKED"

        resp = api_client.patch(
            f"/api/v1/orders/admin/{order.order_number}/status/",
            {"status": "DELIVERED", "notes": "Delivered by rider"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        shipment.refresh_from_db()
        assert shipment.status == "DELIVERED"
        assert shipment.delivered_at is not None
        assert shipment.timeline.filter(status="DELIVERED").exists()

    def test_admin_dashboard_stats_returns_real_sales_series(self, api_client, shipping_method):
        Order.objects.create(
            order_number="ORD-TEST-SERIES-1",
            customer_name="Series User",
            customer_email="series@example.com",
            customer_phone="012444555",
            city_province="Phnom Penh",
            street_address="St 51",
            shipping_method=shipping_method,
            subtotal=Decimal("60.00"),
            shipping_cost=Decimal("0.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("60.00"),
            status="CONFIRMED",
            payment_status="PAID",
        )
        resp = api_client.get("/api/v1/orders/admin/stats/")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert "sales_series" in data
        assert set(data["sales_series"].keys()) == {"7d", "30d", "90d"}
        assert len(data["sales_series"]["7d"]) == 7
        assert sum(pt["revenue"] for pt in data["sales_series"]["7d"]) >= 60.0

    @patch('apps.orders.client.PaymentServiceClient.refund_order', return_value=True)
    @patch('apps.orders.client.ProductServiceClient.release_stock', return_value=True)
    def test_admin_rma_refund_restocks_inventory_and_triggers_payment_refund(
        self, mock_release, mock_refund, api_client, shipping_method
    ):
        from apps.orders.models import ReturnRequest

        res_id = "12345678-abcd-ef01-2345-6789abcdef99"
        order = Order.objects.create(
            order_number="ORD-RMA-REFUND-1",
            customer_name="RMA Customer",
            customer_email="rma@example.com",
            customer_phone="012333444",
            city_province="Phnom Penh",
            street_address="St 200",
            shipping_method=shipping_method,
            subtotal=Decimal("75.00"),
            shipping_cost=Decimal("0.00"),
            tax=Decimal("0.00"),
            total_usd=Decimal("75.00"),
            status="DELIVERED",
            payment_status="PAID",
            stock_reservation_id=res_id,
        )
        rma = ReturnRequest.objects.create(
            order=order,
            reason="Wrong color",
            status="RECEIVED",
            refund_amount_usd=Decimal("75.00"),
        )

        resp = api_client.patch(
            f"/api/v1/orders/admin/returns/{rma.id}/",
            {"status": "REFUNDED", "admin_notes": "Inspected and restocked"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        rma.refresh_from_db()
        order.refresh_from_db()
        assert rma.status == "REFUNDED"
        assert rma.restocked_at is not None
        assert rma.refunded_at is not None
        assert order.payment_status == "REFUNDED"
        mock_release.assert_called_once_with(res_id, allow_restock_confirmed=True)
        mock_refund.assert_called_once()

    @staticmethod
    def _make_order(shipping_method, **overrides):
        defaults = {
            "order_number": "ORD-FACTORY-001",
            "customer_name": "Factory Customer",
            "customer_email": "factory@example.com",
            "customer_phone": "012555666",
            "city_province": "Phnom Penh",
            "street_address": "St 123",
            "shipping_method": shipping_method,
            "subtotal": Decimal("50.00"),
            "shipping_cost": Decimal("2.50"),
            "tax": Decimal("0.00"),
            "total_usd": Decimal("52.50"),
            "status": "PENDING",
            "payment_status": "UNPAID",
            "payment_method": "KHQR",
        }
        defaults.update(overrides)
        return Order.objects.create(**defaults)

    @patch('apps.orders.client.ProductServiceClient.confirm_stock', return_value=False)
    def test_internal_status_update_rolls_back_status_and_payment_on_stock_confirm_failure(
        self, mock_confirm, api_client, shipping_method
    ):
        from apps.orders.models import OrderStatusHistory

        order = self._make_order(
            shipping_method,
            order_number="ORD-SAGA-FAIL-1",
            stock_reservation_id="12345678-1111-2222-3333-444455556666",
        )
        resp = api_client.patch(
            f"/internal/orders/{order.id}/status/",
            {"status": "PROCESSING", "payment_status": "PAID", "notes": "Payment cleared"},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "STOCK_CONFIRM_FAILED"
        order.refresh_from_db()
        assert order.status == "PENDING"
        assert order.payment_status == "UNPAID"
        assert OrderStatusHistory.objects.filter(order=order, to_status="PROCESSING").count() == 0
        mock_confirm.assert_called_once_with("12345678-1111-2222-3333-444455556666")

    @patch('apps.orders.client.PaymentServiceClient.refund_order', return_value=False)
    @patch('apps.orders.client.ProductServiceClient.release_stock', return_value=True)
    def test_admin_rma_refund_fails_closed_when_payment_refund_fails(
        self, mock_release, mock_refund, api_client, shipping_method
    ):
        from apps.orders.models import ReturnRequest, OrderOutboxEvent

        res_id = "12345678-aaaa-bbbb-cccc-6789abcdef99"
        order = self._make_order(
            shipping_method,
            order_number="ORD-RMA-FAIL-1",
            status="DELIVERED",
            payment_status="PAID",
            stock_reservation_id=res_id,
        )
        rma = ReturnRequest.objects.create(
            order=order,
            reason="Damaged seam",
            status="RECEIVED",
            refund_amount_usd=Decimal("52.50"),
        )

        resp = api_client.patch(
            f"/api/v1/orders/admin/returns/{rma.id}/",
            {"status": "REFUNDED", "admin_notes": "Attempt refund"},
            format="json",
        )
        assert resp.status_code == status.HTTP_502_BAD_GATEWAY
        assert resp.json()["error"]["code"] == "PAYMENT_REFUND_FAILED"
        rma.refresh_from_db()
        order.refresh_from_db()
        assert rma.status == "RECEIVED"
        assert rma.restocked_at is not None
        assert rma.refunded_at is None
        assert order.payment_status == "PAID"
        assert not OrderOutboxEvent.objects.filter(
            aggregate_id=str(order.id), event_type="ORDER_REFUNDED"
        ).exists()
        mock_release.assert_called_once_with(res_id, allow_restock_confirmed=True)
        mock_refund.assert_called_once()

    def test_admin_rma_rejects_transition_from_terminal_states(self, api_client, shipping_method):
        from apps.orders.models import ReturnRequest

        order = self._make_order(
            shipping_method,
            order_number="ORD-RMA-TERM-1",
            status="DELIVERED",
            payment_status="REFUNDED",
        )
        rma_refunded = ReturnRequest.objects.create(
            order=order,
            reason="Done",
            status="REFUNDED",
            refund_amount_usd=Decimal("52.50"),
        )
        resp = api_client.patch(
            f"/api/v1/orders/admin/returns/{rma_refunded.id}/",
            {"status": "APPROVED"},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "INVALID_RMA_TRANSITION"

        rma_rejected = ReturnRequest.objects.create(
            order=order,
            reason="No receipt",
            status="REJECTED",
            refund_amount_usd=Decimal("52.50"),
        )
        resp2 = api_client.patch(
            f"/api/v1/orders/admin/returns/{rma_rejected.id}/",
            {"status": "RECEIVED"},
            format="json",
        )
        assert resp2.status_code == status.HTTP_400_BAD_REQUEST
        assert resp2.json()["error"]["code"] == "INVALID_RMA_TRANSITION"

    @patch('apps.orders.client.ProductServiceClient.release_stock', return_value=True)
    def test_customer_cancel_records_jwt_user_id_in_status_history(
        self, mock_release, shipping_method
    ):
        import jwt
        from django.conf import settings
        from apps.orders.models import OrderStatusHistory

        order = self._make_order(
            shipping_method,
            order_number="ORD-CANCEL-UID-1",
            user_id=77,
            status="CONFIRMED",
            payment_status="UNPAID",
            stock_reservation_id="12345678-7777-8888-9999-000011112222",
        )
        access_token = jwt.encode(
            {"user_id": 77, "token_type": "access"},
            settings.JWT_SECRET_KEY,
            algorithm="HS256",
        )
        client = APIClient()
        resp = client.post(
            f"/api/v1/orders/{order.order_number}/cancel/",
            {"reason": "Ordered wrong size"},
            format="json",
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )
        assert resp.status_code == status.HTTP_200_OK
        history = OrderStatusHistory.objects.filter(order=order, to_status="CANCELLED").first()
        assert history is not None
        assert history.changed_by_user_id == 77
        mock_release.assert_called_once()

    def test_full_e2e_order_dispatch_pod_rma_outbox_lifecycle(self, api_client, shipping_method):
        from unittest.mock import Mock
        import jwt
        from django.conf import settings
        from django.core.management import call_command
        from apps.orders.models import Courier, OrderOutboxEvent

        courier = Courier.objects.create(
            courier_code="KHM-99",
            name="Dara Rider",
            phone="012777888",
            vehicle_type="SCOOTER",
            plate_number="PP-1A-9999",
            is_active=True,
        )
        user_token = jwt.encode(
            {"user_id": 88, "token_type": "access"},
            settings.JWT_SECRET_KEY,
            algorithm="HS256",
        )

        # 1. Checkout creates PENDING order + ORDER_PLACED outbox event
        reserved_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        checkout_payload = {
            "name": "Sokha E2E",
            "email": "sokha.e2e@example.com",
            "phone": "012889900",
            "city_province": "Phnom Penh",
            "street_address": "St 310, BKK1",
            "shipping_method": "phnom_penh_express",
            "payment_method": "KHQR",
            "items": [{"variant_id": 501, "quantity": 1, "unit_price": "45.00"}],
        }
        reserve_response = {
            "id": reserved_id,
            "items": [
                {
                    "variant_id": 501,
                    "sku": "LNN-SHIRT-M",
                    "product_title": "Linen Shirt",
                    "product_thumbnail": "/collection/ctrl-blazer.webp",
                    "size": "M",
                    "color": "Sand",
                    "unit_price": "45.00",
                    "quantity": 1,
                }
            ],
        }
        cust_client = APIClient()
        with patch('apps.orders.services.ProductServiceClient.reserve_stock', return_value=reserve_response):
            chk_res = cust_client.post(
                "/api/v1/orders/checkout/",
                checkout_payload,
                format="json",
                HTTP_AUTHORIZATION=f"Bearer {user_token}",
            )
        assert chk_res.status_code == status.HTTP_201_CREATED
        order_data = chk_res.json()["order"]
        order_id = order_data["id"]
        order_number = order_data["order_number"]
        assert OrderOutboxEvent.objects.filter(aggregate_id=order_id, event_type="ORDER_PLACED").exists()

        # 2. Internal payment settlement confirms stock & creates shipment + ORDER_PAID outbox event
        with (
            patch('apps.orders.client.ProductServiceClient.confirm_stock', return_value=True),
            patch('apps.orders.client.NotificationServiceClient.send_order_confirmation', return_value=True),
            patch('apps.orders.client.NotificationServiceClient.notify_admin_new_order', return_value=True),
        ):
            paid_res = api_client.patch(
                f"/internal/orders/{order_id}/status/",
                {"status": "PROCESSING", "payment_status": "PAID"},
                format="json",
            )
        assert paid_res.status_code == status.HTTP_200_OK
        assert OrderOutboxEvent.objects.filter(aggregate_id=order_id, event_type="ORDER_PAID").exists()

        # 3. Admin assigns Courier -> ORDER_SHIPPED outbox + OUT_FOR_DELIVERY shipment
        dispatch_res = api_client.post(
            "/api/v1/orders/admin/dispatch/assign/",
            {"order_number": order_number, "courier_id": str(courier.id)},
            format="json",
        )
        assert dispatch_res.status_code == status.HTTP_200_OK
        shipment_data = dispatch_res.json()["shipment"]
        tracking_number = shipment_data["tracking_number"]
        rider_token = shipment_data["rider_token"]
        delivery_otp = shipment_data["delivery_otp"]
        assert OrderOutboxEvent.objects.filter(aggregate_id=order_id, event_type="ORDER_SHIPPED").exists()

        # 4. Rider completes delivery via POD OTP -> DELIVERED + ORDER_DELIVERED outbox
        rider_client = APIClient()
        pod_res = rider_client.patch(
            f"/api/v1/orders/tracking/{tracking_number}/status/",
            {"status": "DELIVERED", "delivery_otp": delivery_otp},
            format="json",
            HTTP_X_RIDER_TOKEN=rider_token,
        )
        assert pod_res.status_code == status.HTTP_200_OK
        assert "delivery_otp" not in pod_res.json()
        assert OrderOutboxEvent.objects.filter(aggregate_id=order_id, event_type="ORDER_DELIVERED").exists()

        # 5. Customer opens Return / RMA and admin processes APPROVED -> RECEIVED -> REFUNDED
        rma_create_res = cust_client.post(
            f"/api/v1/orders/{order_number}/returns/",
            {"reason": "Sleeve length too short"},
            format="json",
            HTTP_AUTHORIZATION=f"Bearer {user_token}",
        )
        assert rma_create_res.status_code == status.HTTP_201_CREATED
        rma_id = rma_create_res.json()["id"]

        assert api_client.patch(
            f"/api/v1/orders/admin/returns/{rma_id}/",
            {"status": "APPROVED"},
            format="json",
        ).status_code == status.HTTP_200_OK
        assert api_client.patch(
            f"/api/v1/orders/admin/returns/{rma_id}/",
            {"status": "RECEIVED"},
            format="json",
        ).status_code == status.HTTP_200_OK

        with (
            patch('apps.orders.client.ProductServiceClient.release_stock', return_value=True),
            patch('apps.orders.client.PaymentServiceClient.refund_order', return_value=True),
        ):
            refund_res = api_client.patch(
                f"/api/v1/orders/admin/returns/{rma_id}/",
                {"status": "REFUNDED"},
                format="json",
            )
        assert refund_res.status_code == status.HTTP_200_OK
        assert OrderOutboxEvent.objects.filter(aggregate_id=order_id, event_type="ORDER_REFUNDED").exists()

        # 6. Outbox worker reschedules on 500 with next_retry_at, then marks SENT on 201
        fail_resp = Mock(status_code=500, text="upstream down")
        with patch('apps.orders.management.commands.process_outbox.requests.post', return_value=fail_resp):
            call_command('process_outbox', '--limit=50')
        events = list(OrderOutboxEvent.objects.filter(aggregate_id=order_id))
        assert len(events) == 5
        assert all(ev.status == "PENDING" and ev.attempts == 1 and ev.next_retry_at is not None for ev in events)

        OrderOutboxEvent.objects.filter(aggregate_id=order_id).update(next_retry_at=None)
        ok_resp = Mock(status_code=201, text="created")
        with patch('apps.orders.management.commands.process_outbox.requests.post', return_value=ok_resp):
            call_command('process_outbox', '--limit=50')
        events_after = list(OrderOutboxEvent.objects.filter(aggregate_id=order_id))
        assert all(ev.status == "SENT" and ev.next_retry_at is None for ev in events_after)
