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
