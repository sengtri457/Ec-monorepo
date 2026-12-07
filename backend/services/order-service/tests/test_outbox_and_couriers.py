from decimal import Decimal
from unittest.mock import Mock, patch
import pytest
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APIClient

from apps.orders.models import ShippingMethod, Order, DeliveryShipment


@pytest.fixture
def admin_client():
    client = APIClient()
    client.credentials(HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026")
    return client


@pytest.fixture
def express_method(db):
    return ShippingMethod.objects.create(
        code="phnom_penh_express",
        name="Phnom Penh Express",
        rate_usd=Decimal("2.50"),
    )


@pytest.mark.django_db
class TestOutboxAndCouriers:
    def test_admin_couriers_list_and_dispatch_assign_persists_shipment_driver(
        self, admin_client, express_method
    ):
        from apps.orders.models import Courier, OrderOutboxEvent

        call_command("seed_couriers")
        call_command("seed_couriers")  # verify idempotency

        list_res = admin_client.get("/api/v1/orders/admin/couriers/")
        assert list_res.status_code == status.HTTP_200_OK
        couriers = list_res.json().get("results", list_res.json())
        assert len(couriers) >= 5

        courier = Courier.objects.get(courier_code="CR-082")

        order = Order.objects.create(
            order_number="CLO-DISPATCH-103",
            customer_name="Dara Sok",
            customer_email="dara@example.com",
            customer_phone="012777999",
            city_province="Phnom Penh",
            street_address="St 315, Toul Kork",
            shipping_method=express_method,
            subtotal=Decimal("55.00"),
            shipping_cost=Decimal("2.50"),
            tax=Decimal("0.00"),
            total_usd=Decimal("57.50"),
            status="CONFIRMED",
            payment_status="PAID",
        )

        assign_res = admin_client.post(
            "/api/v1/orders/admin/dispatch/assign/",
            {
                "order_number": order.order_number,
                "courier_id": str(courier.id),
            },
            format="json",
        )
        assert assign_res.status_code == status.HTTP_200_OK
        order.refresh_from_db()
        assert order.status == "SHIPPED"

        shipment = DeliveryShipment.objects.get(order=order)
        assert shipment.courier_id == courier.id
        assert shipment.driver_name == courier.name
        assert shipment.driver_phone == courier.phone
        assert shipment.status == "OUT_FOR_DELIVERY"
        assert shipment.timeline.filter(status="OUT_FOR_DELIVERY").exists()
        assert OrderOutboxEvent.objects.filter(
            aggregate_id=str(order.id),
            event_type="ORDER_SHIPPED",
            status="PENDING",
        ).exists()

    def test_process_outbox_delivers_pending_events_and_retries_failures_with_backoff(self, db):
        from apps.orders.models import OrderOutboxEvent

        ev_ok = OrderOutboxEvent.objects.create(
            aggregate_type="order",
            aggregate_id="00000000-0000-0000-0000-000000000001",
            event_type="ORDER_PAID",
            payload={
                "order_id": "00000000-0000-0000-0000-000000000001",
                "order_number": "CLO-OUTBOX-OK",
                "channel": "EMAIL",
                "recipient": "buyer@example.com",
                "subject": "Order Paid",
                "message": "Your payment was verified.",
                "metadata": {},
            },
        )
        ev_fail = OrderOutboxEvent.objects.create(
            aggregate_type="order",
            aggregate_id="00000000-0000-0000-0000-000000000002",
            event_type="ORDER_SHIPPED",
            payload={
                "order_id": "00000000-0000-0000-0000-000000000002",
                "order_number": "CLO-OUTBOX-FAIL",
                "channel": "EMAIL",
                "recipient": "buyer2@example.com",
                "subject": "Order Shipped",
                "message": "On the way.",
                "metadata": {},
            },
        )

        def fake_post(url, json=None, headers=None, timeout=None):
            if json.get("order_number") == "CLO-OUTBOX-OK":
                return Mock(status_code=201)
            return Mock(status_code=503, text="Upstream down")

        with patch("apps.orders.management.commands.process_outbox.requests.post", side_effect=fake_post):
            call_command("process_outbox")

        ev_ok.refresh_from_db()
        ev_fail.refresh_from_db()
        assert ev_ok.status == "SENT"
        assert ev_ok.attempts == 1
        assert ev_fail.status == "PENDING"
        assert ev_fail.attempts == 1
        assert ev_fail.next_retry_at is not None
        assert "503" in ev_fail.last_error

        # Exhaust remaining retries -> marks FAILED at max_attempts (5)
        for _ in range(4):
            ev_fail.next_retry_at = None
            ev_fail.save(update_fields=["next_retry_at"])
            with patch(
                "apps.orders.management.commands.process_outbox.requests.post",
                return_value=Mock(status_code=503, text="Still down"),
            ):
                call_command("process_outbox")
            ev_fail.refresh_from_db()

        assert ev_fail.attempts == 5
        assert ev_fail.status == "FAILED"
