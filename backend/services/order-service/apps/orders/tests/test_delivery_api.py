from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from apps.orders.models import Order, ShippingMethod
from apps.orders.fulfillment import FulfillmentService

class DeliveryAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.shipping_method = ShippingMethod.objects.create(
            code="phnom_penh_express",
            name="Phnom Penh Express (Same Day)",
            rate_usd=Decimal("2.50")
        )
        self.order = Order.objects.create(
            order_number="ORD-API-TEST-01",
            customer_name="Kosal Meng",
            customer_email="kosal@example.com",
            customer_phone="011223344",
            city_province="Phnom Penh",
            street_address="St. 51, BKK1",
            shipping_method=self.shipping_method,
            shipping_cost=Decimal("2.50"),
            subtotal=Decimal("30.00"),
            tax=Decimal("3.00"),
            total_usd=Decimal("35.50"),
            status="PROCESSING",
            payment_status="PAID"
        )
        self.shipment = FulfillmentService.create_shipment_for_order(self.order)

    def test_public_tracking_endpoint(self):
        url = f"/api/v1/orders/tracking/{self.shipment.tracking_number}/"
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.json()
        self.assertEqual(data['tracking_number'], self.shipment.tracking_number)
        self.assertIsNotNone(data['origin_lat'])
        self.assertIsNotNone(data['dest_lat'])

    def test_public_tracking_omits_sensitive_pii(self):
        url = f"/api/v1/orders/tracking/{self.shipment.tracking_number}/"
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.json()
        self.assertNotIn("recipient_phone", data)
        self.assertNotIn("destination_address", data)
        self.assertNotIn("driver_phone", data)
        self.assertNotIn("rider_token", data)
        self.assertNotIn("delivery_otp", data)

    def test_rider_location_stream(self):
        url = f"/api/v1/orders/tracking/{self.shipment.tracking_number}/location/"
        payload = {
            'latitude': 11.5620,
            'longitude': 104.9100,
            'heading': 120.0,
            'speed': 35.0
        }
        res = self.client.patch(
            url,
            payload,
            format='json',
            HTTP_X_RIDER_TOKEN=self.shipment.rider_token,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.shipment.refresh_from_db()
        self.assertEqual(float(self.shipment.current_lat), 11.5620)
        self.assertEqual(self.shipment.status, "OUT_FOR_DELIVERY")

    def test_rider_location_requires_token_or_admin(self):
        url = f"/api/v1/orders/tracking/{self.shipment.tracking_number}/location/"
        payload = {"latitude": 11.5620, "longitude": 104.9100}

        unauth_res = self.client.patch(url, payload, format='json')
        self.assertEqual(unauth_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_customer_delivery_omits_rider_token_while_admin_includes_it(self):
        customer_res = self.client.get(
            f"/api/v1/orders/{self.order.order_number}/delivery/",
            HTTP_X_ORDER_TOKEN=self.order.guest_access_token,
        )
        self.assertEqual(customer_res.status_code, status.HTTP_200_OK)
        self.assertNotIn("rider_token", customer_res.json())
        self.assertEqual(customer_res.json()["delivery_otp"], self.shipment.delivery_otp)

        admin_res = self.client.get(
            f"/api/v1/orders/admin/{self.order.order_number}/",
            HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
        )
        self.assertEqual(admin_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            admin_res.json()["shipment"]["rider_token"],
            self.shipment.rider_token,
        )
        self.assertEqual(
            admin_res.json()["shipment"]["delivery_otp"],
            self.shipment.delivery_otp,
        )

        session_spoof_res = self.client.get(
            f"/api/v1/orders/{self.order.order_number}/",
            HTTP_X_SESSION_KEY=self.order.guest_access_token,
        )
        self.assertEqual(session_spoof_res.status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_delivery_blocks_unauthorized_and_null_token(self):
        # 1. Unauthenticated request without token gets 403
        no_token_res = self.client.get(f"/api/v1/orders/{self.order.order_number}/delivery/")
        self.assertEqual(no_token_res.status_code, status.HTTP_403_FORBIDDEN)

        # 2. Even if order has guest_access_token=None, request without token must still get 403
        self.order.guest_access_token = None
        self.order.save(update_fields=['guest_access_token'])
        null_order_res = self.client.get(f"/api/v1/orders/{self.order.order_number}/delivery/")
        self.assertEqual(null_order_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_customer_delivery_allows_staff_admin_and_internal_key(self):
        # Internal service key can access delivery endpoint
        internal_res = self.client.get(
            f"/api/v1/orders/{self.order.order_number}/delivery/",
            HTTP_X_INTERNAL_SERVICE_KEY="ec-internal-shared-secret-key-2026",
        )
        self.assertEqual(internal_res.status_code, status.HTTP_200_OK)

    def test_tracking_view_returns_recipient_pii_only_with_valid_rider_token(self):
        anon = self.client.get(f"/api/v1/orders/tracking/{self.shipment.tracking_number}/")
        self.assertEqual(anon.status_code, status.HTTP_200_OK)
        self.assertNotIn("recipient_phone", anon.json())
        self.assertNotIn("delivery_otp", anon.json())

        rider = self.client.get(
            f"/api/v1/orders/tracking/{self.shipment.tracking_number}/",
            HTTP_X_RIDER_TOKEN=self.shipment.rider_token,
        )
        self.assertEqual(rider.status_code, status.HTTP_200_OK)
        self.assertEqual(rider.json()["recipient_phone"], self.shipment.recipient_phone)
        self.assertEqual(rider.json()["recipient_name"], self.shipment.recipient_name)
        self.assertNotIn("delivery_otp", rider.json())
        self.assertNotIn("rider_token", rider.json())

    def test_rider_status_endpoint_requires_pod_otp_or_photo_for_delivered(self):
        # Unauthenticated / missing rider token fails closed
        unauth = self.client.patch(
            f"/api/v1/orders/tracking/{self.shipment.tracking_number}/status/",
            {"status": "OUT_FOR_DELIVERY"},
            format="json",
        )
        self.assertEqual(unauth.status_code, status.HTTP_403_FORBIDDEN)

        # Missing OTP and proof photo must fail closed with 400
        bad = self.client.patch(
            f"/api/v1/orders/tracking/{self.shipment.tracking_number}/status/",
            {"status": "DELIVERED"},
            format="json",
            HTTP_X_RIDER_TOKEN=self.shipment.rider_token,
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Wrong OTP fails closed
        wrong = self.client.patch(
            f"/api/v1/orders/tracking/{self.shipment.tracking_number}/status/",
            {"status": "DELIVERED", "delivery_otp": "000000"},
            format="json",
            HTTP_X_RIDER_TOKEN=self.shipment.rider_token,
        )
        self.assertEqual(wrong.status_code, status.HTTP_400_BAD_REQUEST)

        # FAILED_ATTEMPT requires non-empty failure_reason
        bad_fail = self.client.patch(
            f"/api/v1/orders/tracking/{self.shipment.tracking_number}/status/",
            {"status": "FAILED_ATTEMPT"},
            format="json",
            HTTP_X_RIDER_TOKEN=self.shipment.rider_token,
        )
        self.assertEqual(bad_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid OTP succeeds and syncs Order + Shipment
        ok = self.client.patch(
            f"/api/v1/orders/tracking/{self.shipment.tracking_number}/status/",
            {"status": "DELIVERED", "delivery_otp": self.shipment.delivery_otp},
            format="json",
            HTTP_X_RIDER_TOKEN=self.shipment.rider_token,
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertNotIn("delivery_otp", ok.json())
        self.shipment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.shipment.status, "DELIVERED")
        self.assertEqual(self.order.status, "DELIVERED")
        self.assertIsNotNone(self.shipment.delivered_at)

