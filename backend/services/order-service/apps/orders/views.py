import datetime
import hmac
import logging
from django.conf import settings
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from rest_framework import status, generics, permissions
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection, transaction
from django.utils import timezone
from apps.orders.models import (
    Order,
    ShippingMethod,
    OrderStatusHistory,
    DeliveryShipment,
    DeliveryTimelineEvent,
    ReturnRequest,
    Courier,
)
from apps.orders.outbox import enqueue_order_outbox_event
from apps.orders.serializers import (
    OrderSerializer,
    ShippingMethodSerializer,
    CheckoutInputSerializer,
    OrderStatusUpdateSerializer,
    DeliveryShipmentSerializer,
    AdminDeliveryShipmentSerializer,
    RiderDeliveryShipmentSerializer,
    PublicDeliveryShipmentSerializer,
    RiderLocationUpdateSerializer,
    RiderStatusUpdateSerializer,
    CourierSerializer,
    DispatchAssignSerializer,
    AdminOrderListSerializer,
    AdminOrderDetailSerializer,
    ReturnRequestSerializer,
    ReturnRequestCreateSerializer,
    AdminReturnUpdateSerializer,
)
from apps.core.admin_permissions import IsAdminOrStaffUser
from apps.core.permissions import IsInternalService, has_valid_internal_key
from apps.orders.services import CheckoutService
from apps.orders.client import ProductServiceClient, NotificationServiceClient, PaymentServiceClient
from apps.cart.views import get_or_create_cart, get_current_user_id

logger = logging.getLogger(__name__)


def _is_order_authorized(request, order: Order) -> bool:
    if has_valid_internal_key(request):
        return True
    try:
        if IsAdminOrStaffUser().has_permission(request, None):
            return True
    except Exception:
        pass
    user_id = get_current_user_id(request)
    if user_id and order.user_id == user_id:
        return True
    token = request.headers.get('X-Order-Token') or request.query_params.get('token') or ''
    expected_token = order.guest_access_token or ''
    if expected_token and token and hmac.compare_digest(token, expected_token):
        return True
    return False


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        db_status = "healthy"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception as exc:
            logger.exception("Order service health check database error")
            db_status = f"unhealthy: {exc}" if settings.DEBUG else "unhealthy"

        return Response({
            "service": "order-service",
            "status": "healthy" if db_status == "healthy" else "degraded",
            "database": db_status,
            "timestamp": timezone.now().isoformat()
        }, status=status.HTTP_200_OK if db_status == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE)

class ShippingMethodListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    queryset = ShippingMethod.objects.filter(is_active=True)
    serializer_class = ShippingMethodSerializer
    pagination_class = None

class CheckoutView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = CheckoutInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        customer_data = serializer.validated_data

        user_id = get_current_user_id(request)
        cart = None
        items_data = customer_data.get('items')

        if not items_data:
            cart = get_or_create_cart(request)
            selected_items = cart.items.filter(is_selected=True)
            if not selected_items.exists():
                return Response(
                    {"error": {"code": "EMPTY_CART", "message": "No selected items in bag to checkout."}},
                    status=status.HTTP_400_BAD_REQUEST
                )
            items_data = [
                {
                    'variant_id': ci.variant_id,
                    'quantity': ci.quantity,
                    'product_title': ci.product_title,
                    'sku': ci.sku,
                    'size': ci.size,
                    'color': ci.color,
                    'unit_price': ci.unit_price,
                }
                for ci in selected_items
            ]

        # Only internal debug callers may bypass stock reservation
        skip_reservation = bool(
            settings.DEBUG
            and has_valid_internal_key(request)
            and request.headers.get('X-Skip-Stock-Reservation', '').lower() == 'true'
        )

        order = CheckoutService.process_checkout(
            customer_data=customer_data,
            items_data=items_data,
            user_id=user_id,
            cart=cart,
            skip_reservation=skip_reservation
        )

        pay_method = customer_data.get('payment_method', 'KHQR').upper()
        if pay_method == 'COD':
            if order.stock_reservation_id:
                if not ProductServiceClient.confirm_stock(str(order.stock_reservation_id)):
                    ProductServiceClient.release_stock(str(order.stock_reservation_id))
                    order.delete()
                    return Response(
                        {"error": {"code": "STOCK_CONFIRM_FAILED", "message": "Failed to confirm reserved stock for COD order."}},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            order.status = 'CONFIRMED'
            order.save(update_fields=['status', 'updated_at'])
            OrderStatusHistory.objects.create(
                order=order,
                from_status='PENDING',
                to_status='CONFIRMED',
                changed_by_user_id=user_id,
                notes='COD order confirmed at checkout',
            )
            from apps.orders.fulfillment import FulfillmentService
            FulfillmentService.create_shipment_for_order(order, payment_method='COD')
            order.refresh_from_db()
            NotificationServiceClient.notify_admin_new_order(
                order, payment_method='COD', event_type='NEW_ORDER_COD'
            )
        else:
            NotificationServiceClient.notify_admin_new_order(
                order, payment_method=pay_method, event_type='NEW_ORDER_PLACED'
            )

        response_data = {
            'order': OrderSerializer(order).data,
            'guest_access_token': order.guest_access_token,
            'message': 'Order created successfully.'
        }
        return Response(response_data, status=status.HTTP_201_CREATED)

class OrderListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = OrderSerializer

    def get_queryset(self):
        user_id = get_current_user_id(self.request)
        if user_id:
            return Order.objects.filter(user_id=user_id).prefetch_related('items')
        return Order.objects.none()

class OrderDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = OrderSerializer
    lookup_field = 'order_number'

    def get_queryset(self):
        user_id = get_current_user_id(self.request)
        token = (
            self.request.headers.get('X-Order-Token') or
            self.request.query_params.get('token')
        )

        # Authenticated users can retrieve their own orders (or orders matching token)
        if user_id:
            query = Q(user_id=user_id)
            if token:
                query |= Q(guest_access_token=token)
            return Order.objects.filter(query).prefetch_related('items')

        # Unauthenticated / guest users MUST supply the cryptographic guest_access_token
        if token:
            return Order.objects.filter(guest_access_token=token).prefetch_related('items')

        # Prevent enumeration / IDOR: unauthenticated requests without token get empty queryset -> 404
        return Order.objects.none()

class InternalOrderSummaryView(APIView):
    permission_classes = [IsInternalService]

    def get(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id)
        except Order.DoesNotExist:
            return Response({"error": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        return Response({
            "id": str(order.id),
            "order_number": order.order_number,
            "user_id": order.user_id,
            "guest_access_token": order.guest_access_token,
            "total_usd": str(order.total_usd),
            "total_khr": order.total_khr,
            "payment_status": order.payment_status,
            "status": order.status,
        }, status=status.HTTP_200_OK)


class InternalOrderStatusUpdateView(APIView):
    permission_classes = [IsInternalService]

    def patch(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id)
        except Order.DoesNotExist:
            return Response({"error": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        old_status = order.status
        old_payment_status = order.payment_status

        if old_status == 'CANCELLED':
            return Response(
                {"error": {"code": "ORDER_ALREADY_CANCELLED", "message": "Cannot update status of a cancelled order."}},
                status=status.HTTP_400_BAD_REQUEST
            )

        target_status = data.get('status', old_status)
        target_payment_status = data.get('payment_status', old_payment_status)
        transitioning_to_paid = (target_payment_status == 'PAID' and old_payment_status != 'PAID')

        if transitioning_to_paid and order.stock_reservation_id:
            if not ProductServiceClient.confirm_stock(str(order.stock_reservation_id)):
                return Response(
                    {"error": {"code": "STOCK_CONFIRM_FAILED", "message": "Failed to confirm reserved stock for order."}},
                    status=status.HTTP_400_BAD_REQUEST
                )

        order.status = target_status
        order.payment_status = target_payment_status
        order.save(update_fields=['status', 'payment_status', 'updated_at'])

        if 'status' in data and data['status'] != old_status:
            OrderStatusHistory.objects.create(
                order=order,
                from_status=old_status,
                to_status=data['status'],
                changed_by_user_id=data.get('changed_by_user_id'),
                notes=data.get('notes', 'Internal service status update')
            )

        # On successful payment, provision delivery shipment and dispatch customer notification
        if transitioning_to_paid:
            from apps.orders.fulfillment import FulfillmentService
            pay_method = order.payment_method or 'KHQR'
            FulfillmentService.create_shipment_for_order(order, payment_method=pay_method)

            NotificationServiceClient.send_order_confirmation(order)
            NotificationServiceClient.notify_admin_new_order(
                order, payment_method=pay_method, event_type='ORDER_PAID'
            )
            enqueue_order_outbox_event(
                order,
                'ORDER_PAID',
                subject=f'Payment Verified for Order {order.order_number}',
                message=f'Your payment for order {order.order_number} has been confirmed.',
            )

        return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)


class InternalOrderExtendReservationView(APIView):
    permission_classes = [IsInternalService]

    def post(self, request, order_id):
        from rest_framework.exceptions import ValidationError as DRFValidationError

        order = Order.objects.prefetch_related('items').filter(id=order_id).first()
        if not order:
            return Response({"error": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        if order.status == 'CANCELLED' or order.payment_status == 'PAID':
            return Response(
                {"error": {"code": "ORDER_NOT_PAYABLE", "message": "Order is no longer eligible for stock reservation."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ttl_minutes = int(request.data.get('ttl_minutes', 15))
        except (TypeError, ValueError):
            ttl_minutes = 15
        ttl_minutes = max(1, min(ttl_minutes, 120))

        if order.stock_reservation_id:
            extended, status_code = ProductServiceClient.extend_stock(
                str(order.stock_reservation_id),
                ttl_minutes=ttl_minutes,
            )
            if extended:
                return Response(
                    {
                        "order_id": str(order.id),
                        "stock_reservation_id": str(order.stock_reservation_id),
                        "status": "EXTENDED",
                    },
                    status=status.HTTP_200_OK,
                )
            if status_code >= 500:
                return Response(
                    {"error": {"code": "PRODUCT_SERVICE_UNAVAILABLE", "message": "Unable to contact product-service."}},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        items_payload = [
            {"variant_id": item.variant_id, "quantity": item.quantity}
            for item in order.items.all()
        ]
        if not items_payload:
            return Response(
                {"error": {"code": "STOCK_UNAVAILABLE", "message": "Order has no items to reserve."}},
                status=status.HTTP_409_CONFLICT,
            )

        try:
            new_res = ProductServiceClient.reserve_stock(
                items=items_payload,
                order_id=order.order_number,
            )
        except DRFValidationError as exc:
            detail_text = str(exc).lower()
            if "unavailable" in detail_text:
                return Response(
                    {"error": {"code": "PRODUCT_SERVICE_UNAVAILABLE", "message": "Unable to contact product-service."}},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            return Response(
                {"error": {"code": "STOCK_UNAVAILABLE", "message": "Reserved stock expired and items are no longer available."}},
                status=status.HTTP_409_CONFLICT,
            )

        order.stock_reservation_id = new_res.get('id')
        order.save(update_fields=['stock_reservation_id', 'updated_at'])
        return Response(
            {
                "order_id": str(order.id),
                "stock_reservation_id": str(order.stock_reservation_id),
                "status": "RE_RESERVED",
            },
            status=status.HTTP_200_OK,
        )

def _is_staff_or_admin(request, view) -> bool:
    try:
        return IsAdminOrStaffUser().has_permission(request, view)
    except (PermissionDenied, AuthenticationFailed):
        return False


def _is_rider_or_admin_authorized(request, view, shipment: DeliveryShipment) -> bool:
    received_rider_token = (
        request.headers.get('X-Rider-Token')
        or request.query_params.get('token')
        or ''
    )
    if shipment.rider_token and received_rider_token and hmac.compare_digest(
        received_rider_token, shipment.rider_token
    ):
        return True
    return _is_staff_or_admin(request, view)


class PublicDeliveryTrackingView(APIView):
    permission_classes = [permissions.AllowAny]

    def _is_rider_or_admin(self, request, shipment: DeliveryShipment) -> bool:
        return _is_rider_or_admin_authorized(request, self, shipment)

    def get(self, request, tracking_number):
        query_val = tracking_number.strip()
        shipment = DeliveryShipment.objects.prefetch_related('timeline').filter(
            Q(tracking_number__iexact=query_val) | Q(order__order_number__iexact=query_val)
        ).first()

        if not shipment:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": f"Tracking number '{tracking_number}' not found."}},
                status=status.HTTP_404_NOT_FOUND
            )

        if _is_staff_or_admin(request, self):
            serializer = DeliveryShipmentSerializer(shipment)
        elif self._is_rider_or_admin(request, shipment):
            serializer = RiderDeliveryShipmentSerializer(shipment)
        else:
            serializer = PublicDeliveryShipmentSerializer(shipment)
        return Response(serializer.data, status=status.HTTP_200_OK)

class OrderDetailDeliveryView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, order_number):
        try:
            order = Order.objects.get(order_number=order_number)
        except Order.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Order not found."}},
                status=status.HTTP_404_NOT_FOUND
            )

        if not _is_order_authorized(request, order):
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Access denied to order delivery information."}},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            shipment = order.shipment
        except DeliveryShipment.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_DISPATCHED", "message": "Fulfillment not yet created for this order."}},
                status=status.HTTP_404_NOT_FOUND
            )

        return Response(DeliveryShipmentSerializer(shipment).data, status=status.HTTP_200_OK)

class RiderLocationUpdateView(APIView):
    permission_classes = [permissions.AllowAny]

    def patch(self, request, tracking_number):
        try:
            shipment = DeliveryShipment.objects.get(tracking_number__iexact=tracking_number.strip())
        except DeliveryShipment.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Shipment not found."}},
                status=status.HTTP_404_NOT_FOUND
            )

        if not _is_rider_or_admin_authorized(request, self, shipment):
            raise PermissionDenied("Valid X-Rider-Token or administrator credentials required.")

        serializer = RiderLocationUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        shipment.current_lat = validated['latitude']
        shipment.current_lng = validated['longitude']
        if 'heading' in validated:
            shipment.heading = validated['heading']
        if 'speed' in validated:
            shipment.speed = validated['speed']

        # Transition status to OUT_FOR_DELIVERY if first live location ping
        if shipment.status in ['PENDING_DISPATCH', 'PACKED', 'PICKED_UP']:
            shipment.status = 'OUT_FOR_DELIVERY'
            shipment.order.status = 'SHIPPED'
            shipment.order.save(update_fields=['status', 'updated_at'])
            DeliveryTimelineEvent.objects.create(
                shipment=shipment,
                status='OUT_FOR_DELIVERY',
                title='Courier En Route with Live GPS',
                description=f'Rider {shipment.driver_name} is navigating with live coordinates.',
                location=shipment.destination_city
            )

        shipment.save(update_fields=['current_lat', 'current_lng', 'heading', 'speed', 'status', 'updated_at'])
        return Response(PublicDeliveryShipmentSerializer(shipment).data, status=status.HTTP_200_OK)


class RiderStatusUpdateView(APIView):
    permission_classes = [permissions.AllowAny]

    def patch(self, request, tracking_number):
        try:
            shipment = DeliveryShipment.objects.select_related('order').get(
                tracking_number__iexact=tracking_number.strip()
            )
        except DeliveryShipment.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Shipment not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not _is_rider_or_admin_authorized(request, self, shipment):
            raise PermissionDenied("Valid X-Rider-Token or administrator credentials required.")

        serializer = RiderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        new_status = validated['status']
        delivery_otp = (validated.get('delivery_otp') or '').strip()
        proof_photo_url = (validated.get('proof_photo_url') or '').strip()
        failure_reason = (validated.get('failure_reason') or '').strip()
        notes = (validated.get('notes') or '').strip()
        now = timezone.now()

        if new_status == 'DELIVERED':
            otp_valid = (
                bool(delivery_otp)
                and bool(shipment.delivery_otp)
                and hmac.compare_digest(delivery_otp, shipment.delivery_otp)
            )
            photo_valid = proof_photo_url.startswith(('http://', 'https://', '/'))
            if not (otp_valid or photo_valid):
                return Response(
                    {
                        "error": {
                            "code": "POD_REQUIRED",
                            "message": "Valid 6-digit delivery OTP or proof photo URL is required to complete delivery.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        elif new_status == 'FAILED_ATTEMPT' and not failure_reason:
            return Response(
                {
                    "error": {
                        "code": "FAILURE_REASON_REQUIRED",
                        "message": "Failure reason is required when reporting a failed delivery attempt.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            shipment.status = new_status
            update_fields = ['status', 'updated_at']
            if new_status in ('PICKED_UP', 'OUT_FOR_DELIVERY') and not shipment.dispatched_at:
                shipment.dispatched_at = now
                update_fields.append('dispatched_at')
            if new_status == 'DELIVERED':
                shipment.delivered_at = now
                update_fields.append('delivered_at')
                if proof_photo_url:
                    shipment.proof_photo_url = proof_photo_url
                    update_fields.append('proof_photo_url')
            elif new_status == 'FAILED_ATTEMPT':
                shipment.failure_reason = failure_reason
                update_fields.append('failure_reason')

            shipment.save(update_fields=update_fields)

            order = shipment.order
            prev_order_status = order.status
            if new_status == 'DELIVERED' and order.status != 'DELIVERED':
                order.status = 'DELIVERED'
                order.save(update_fields=['status', 'updated_at'])
                OrderStatusHistory.objects.create(
                    order=order,
                    from_status=prev_order_status,
                    to_status='DELIVERED',
                    notes=notes or 'Completed by courier via POD verification.',
                )
                enqueue_order_outbox_event(
                    order,
                    'ORDER_DELIVERED',
                    subject=f'Order {order.order_number} Delivered',
                    message=f'Your order {order.order_number} has been delivered.',
                )
            elif new_status == 'OUT_FOR_DELIVERY' and order.status in ('CONFIRMED', 'PROCESSING'):
                order.status = 'SHIPPED'
                order.save(update_fields=['status', 'updated_at'])
                OrderStatusHistory.objects.create(
                    order=order,
                    from_status=prev_order_status,
                    to_status='SHIPPED',
                    notes=notes or 'Marked out for delivery by courier.',
                )

            title_map = {
                'PICKED_UP': 'Picked Up by Courier',
                'OUT_FOR_DELIVERY': 'Out for Delivery',
                'DELIVERED': 'Delivered to Customer',
                'FAILED_ATTEMPT': 'Delivery Attempt Failed',
            }
            desc = (
                failure_reason
                if new_status == 'FAILED_ATTEMPT'
                else (notes or f'Courier updated status to {new_status}.')
            )
            DeliveryTimelineEvent.objects.create(
                shipment=shipment,
                status=new_status,
                title=title_map[new_status],
                description=desc,
                location=shipment.destination_city,
                occurred_at=now,
            )

        serializer_cls = (
            DeliveryShipmentSerializer
            if _is_staff_or_admin(request, self)
            else RiderDeliveryShipmentSerializer
        )
        return Response(serializer_cls(shipment).data, status=status.HTTP_200_OK)

class InternalShipmentStatusUpdateView(APIView):
    permission_classes = [IsInternalService]

    def patch(self, request, tracking_number):
        try:
            shipment = DeliveryShipment.objects.get(tracking_number__iexact=tracking_number.strip())
        except DeliveryShipment.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Shipment not found."}},
                status=status.HTTP_404_NOT_FOUND
            )

        new_status = request.data.get('status')
        if not new_status or new_status not in dict(DeliveryShipment.STATUS_CHOICES):
            return Response(
                {"error": {"code": "INVALID_STATUS", "message": "Invalid shipment status."}},
                status=status.HTTP_400_BAD_REQUEST
            )

        shipment.status = new_status
        now = timezone.now()
        if new_status == 'DELIVERED':
            shipment.delivered_at = now
            shipment.order.status = 'DELIVERED'
            shipment.order.save(update_fields=['status', 'updated_at'])
        elif new_status == 'OUT_FOR_DELIVERY':
            shipment.order.status = 'SHIPPED'
            shipment.order.save(update_fields=['status', 'updated_at'])

        shipment.save(update_fields=['status', 'delivered_at', 'updated_at'])

        title = request.data.get('title') or f"Status updated to {new_status}"
        description = request.data.get('description', '')
        location = request.data.get('location', '')

        DeliveryTimelineEvent.objects.create(
            shipment=shipment,
            status=new_status,
            title=title,
            description=description,
            location=location,
            occurred_at=now
        )

        return Response(AdminDeliveryShipmentSerializer(shipment).data, status=status.HTTP_200_OK)

class AdminOrderListView(APIView):
    permission_classes = [IsAdminOrStaffUser]

    def get(self, request):
        qs = Order.objects.select_related('shipping_method').prefetch_related('items').all().order_by('-created_at')

        # Filters
        order_status = request.query_params.get('status')
        if order_status and order_status.upper() != 'ALL':
            qs = qs.filter(status=order_status.upper())

        payment_status = request.query_params.get('payment_status')
        if payment_status and payment_status.upper() != 'ALL':
            qs = qs.filter(payment_status=payment_status.upper())

        search = request.query_params.get('search')
        if search:
            search = search.strip()
            qs = qs.filter(
                Q(order_number__icontains=search) |
                Q(customer_name__icontains=search) |
                Q(customer_phone__icontains=search) |
                Q(customer_email__icontains=search)
            )

        try:
            limit = int(request.query_params.get('limit', '50'))
            offset = int(request.query_params.get('offset', '0'))
        except (TypeError, ValueError):
            return Response(
                {"error": {"code": "INVALID_PAGINATION", "message": "Parameters 'limit' and 'offset' must be integers."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if limit < 1 or offset < 0:
            return Response(
                {"error": {"code": "INVALID_PAGINATION", "message": "'limit' must be >= 1 and 'offset' must be >= 0."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        limit = min(limit, 200)
        total_count = qs.count()

        serializer = AdminOrderListSerializer(qs[offset:offset+limit], many=True)
        return Response({
            "count": total_count,
            "results": serializer.data
        }, status=status.HTTP_200_OK)

class AdminOrderDetailView(APIView):
    permission_classes = [IsAdminOrStaffUser]

    def get(self, request, order_number):
        try:
            order = Order.objects.select_related('shipping_method').prefetch_related('items', 'status_history').get(order_number=order_number)
        except Order.DoesNotExist:
            return Response({"error": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdminOrderDetailSerializer(order)
        return Response(serializer.data, status=status.HTTP_200_OK)

class AdminOrderStatusUpdateView(APIView):
    permission_classes = [IsAdminOrStaffUser]

    def patch(self, request, order_number):
        try:
            order = Order.objects.get(order_number=order_number)
        except Order.DoesNotExist:
            return Response({"error": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        old_status = order.status
        old_payment = order.payment_status

        if old_status == 'CANCELLED':
            return Response(
                {"error": {"code": "ORDER_ALREADY_CANCELLED", "message": "Cannot modify an already cancelled order."}},
                status=status.HTTP_400_BAD_REQUEST
            )

        target_status = data.get('status', old_status)
        target_payment = data.get('payment_status', old_payment)
        transitioning_to_paid = (target_payment == 'PAID' and old_payment != 'PAID')

        if transitioning_to_paid and order.stock_reservation_id:
            if not ProductServiceClient.confirm_stock(str(order.stock_reservation_id)):
                return Response(
                    {"error": {"code": "STOCK_CONFIRM_FAILED", "message": "Failed to confirm reserved stock for order."}},
                    status=status.HTTP_400_BAD_REQUEST
                )

        order.status = target_status
        order.payment_status = target_payment
        order.save(update_fields=['status', 'payment_status', 'updated_at'])

        if ('status' in data and data['status'] != old_status) or ('payment_status' in data and data['payment_status'] != old_payment):
            OrderStatusHistory.objects.create(
                order=order,
                from_status=old_status,
                to_status=order.status,
                changed_by_user_id=getattr(request, 'admin_user_id', None),
                notes=data.get('notes', 'Admin dashboard status update')
            )

        if transitioning_to_paid:
            from apps.orders.fulfillment import FulfillmentService
            pay_method = order.payment_method or 'KHQR'
            FulfillmentService.create_shipment_for_order(order, payment_method=pay_method)
            NotificationServiceClient.send_order_confirmation(order)
            NotificationServiceClient.notify_admin_new_order(
                order, payment_method=pay_method, event_type='ORDER_PAID'
            )
            enqueue_order_outbox_event(
                order,
                'ORDER_PAID',
                subject=f'Payment Verified for Order {order.order_number}',
                message=f'Your payment for order {order.order_number} has been confirmed.',
            )

        if 'status' in data and order.status != old_status:
            shipment_map = {
                'SHIPPED': ('OUT_FOR_DELIVERY', 'Dispatched Out for Delivery'),
                'DELIVERED': ('DELIVERED', 'Order Delivered'),
                'CANCELLED': ('RETURNED', 'Order Cancelled & Returned'),
            }
            if order.status in shipment_map:
                try:
                    shipment = order.shipment
                except DeliveryShipment.DoesNotExist:
                    shipment = None
                if shipment:
                    target_ship_status, timeline_title = shipment_map[order.status]
                    now = timezone.now()
                    shipment.status = target_ship_status
                    update_fields = ['status', 'updated_at']
                    if target_ship_status == 'DELIVERED':
                        shipment.delivered_at = now
                        update_fields.append('delivered_at')
                    shipment.save(update_fields=update_fields)
                    DeliveryTimelineEvent.objects.create(
                        shipment=shipment,
                        status=target_ship_status,
                        title=timeline_title,
                        description=data.get('notes', '') or f"Admin updated order status to {order.status}.",
                        location=shipment.destination_city,
                        occurred_at=now,
                    )

        if order.status == 'CANCELLED' and old_status != 'CANCELLED':
            if order.stock_reservation_id:
                ProductServiceClient.release_stock(str(order.stock_reservation_id), allow_restock_confirmed=True)

        order.refresh_from_db()
        return Response(AdminOrderDetailSerializer(order).data, status=status.HTTP_200_OK)

class AdminDashboardStatsView(APIView):
    permission_classes = [IsAdminOrStaffUser]

    @staticmethod
    def _build_sales_series(days: int) -> list[dict]:
        today = timezone.localdate()
        start_date = today - datetime.timedelta(days=days - 1)
        start_dt = timezone.make_aware(datetime.datetime.combine(start_date, datetime.time.min))

        rows = (
            Order.objects.filter(created_at__gte=start_dt)
            .exclude(status='CANCELLED')
            .filter(Q(payment_status='PAID') | Q(status__in=['CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED']))
            .annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(revenue=Sum('total_usd'), orders=Count('id'))
        )
        by_day = {
            row['day']: {
                'revenue': float(row['revenue'] or 0),
                'orders': int(row['orders'] or 0),
            }
            for row in rows
            if row['day'] is not None
        }
        series = []
        for offset in range(days):
            d = start_date + datetime.timedelta(days=offset)
            bucket = by_day.get(d, {'revenue': 0.0, 'orders': 0})
            series.append({
                'date': d.isoformat(),
                'revenue': bucket['revenue'],
                'orders': bucket['orders'],
            })
        return series

    def get(self, request):
        total_revenue = Order.objects.filter(payment_status='PAID').aggregate(Sum('total_usd'))['total_usd__sum'] or 0
        total_orders = Order.objects.count()
        pending_fulfillment = Order.objects.filter(
            Q(status__in=['CONFIRMED', 'PROCESSING']) | Q(status='PENDING', payment_method='COD')
        ).count()
        dispatched_count = Order.objects.filter(status='SHIPPED').count()

        recent_orders = Order.objects.select_related('shipping_method').order_by('-created_at')[:10]
        sales_series = {
            "7d": self._build_sales_series(7),
            "30d": self._build_sales_series(30),
            "90d": self._build_sales_series(90),
        }

        return Response({
            "total_revenue": float(total_revenue),
            "total_orders": total_orders,
            "pending_fulfillment_count": pending_fulfillment,
            "dispatched_count": dispatched_count,
            "recent_orders": AdminOrderListSerializer(recent_orders, many=True).data,
            "sales_series": sales_series,
        }, status=status.HTTP_200_OK)


class CustomerOrderCancelView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, order_number):
        order = Order.objects.filter(order_number=order_number).first()
        if not order:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Order not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not _is_order_authorized(request, order):
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Access denied to cancel this order."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        reason = str((request.data or {}).get('reason', '')).strip()[:500]
        now = timezone.now()

        with transaction.atomic():
            order = Order.objects.select_for_update().get(id=order.id)
            if order.status not in ('PENDING', 'CONFIRMED', 'PROCESSING'):
                return Response(
                    {
                        "error": {
                            "code": "CANNOT_CANCEL_ORDER",
                            "message": f"Order in status {order.status} cannot be self-cancelled.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            old_status = order.status
            order.status = 'CANCELLED'
            order.save(update_fields=['status', 'updated_at'])

            user_id = get_current_user_id(request)
            OrderStatusHistory.objects.create(
                order=order,
                from_status=old_status,
                to_status='CANCELLED',
                changed_by_user_id=user_id,
                notes=reason or 'Cancelled by customer.',
            )

            shipment = getattr(order, 'shipment', None)
            if shipment and shipment.status != 'RETURNED':
                shipment.status = 'RETURNED'
                shipment.save(update_fields=['status', 'updated_at'])
                DeliveryTimelineEvent.objects.create(
                    shipment=shipment,
                    status='RETURNED',
                    title='Order Cancelled & Returned to Hub',
                    description=reason or 'Order cancelled by customer before dispatch.',
                    location=shipment.destination_city,
                    occurred_at=now,
                )
            enqueue_order_outbox_event(
                order,
                'ORDER_CANCELLED',
                subject=f'Order {order.order_number} Cancelled',
                message=reason or f'Your order {order.order_number} has been cancelled.',
            )

        if order.stock_reservation_id:
            ProductServiceClient.release_stock(
                str(order.stock_reservation_id),
                allow_restock_confirmed=True,
            )

        if order.payment_status == 'PAID':
            refunded = PaymentServiceClient.refund_order(
                str(order.id),
                reason=reason or 'Customer cancelled order',
            )
            if refunded:
                order.payment_status = 'REFUNDED'
                order.save(update_fields=['payment_status', 'updated_at'])

        order.refresh_from_db()
        return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)


class CustomerReturnRequestView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, order_number):
        order = Order.objects.filter(order_number=order_number).first()
        if not order:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Order not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not _is_order_authorized(request, order):
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Access denied to request return for this order."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        if order.status != 'DELIVERED':
            return Response(
                {
                    "error": {
                        "code": "RETURN_NOT_ALLOWED",
                        "message": "Returns can only be requested for delivered orders.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if order.returns.filter(status__in=('REQUESTED', 'APPROVED', 'RECEIVED')).exists():
            return Response(
                {
                    "error": {
                        "code": "RETURN_ALREADY_OPEN",
                        "message": "An active return request already exists for this order.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ReturnRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        rma = ReturnRequest.objects.create(
            order=order,
            reason=serializer.validated_data['reason'].strip(),
            status='REQUESTED',
            refund_amount_usd=order.total_usd,
        )
        return Response(ReturnRequestSerializer(rma).data, status=status.HTTP_201_CREATED)


class AdminReturnListView(APIView):
    permission_classes = [IsAdminOrStaffUser]

    def get(self, request):
        qs = ReturnRequest.objects.select_related('order').order_by('-created_at')
        status_filter = request.query_params.get('status')
        if status_filter and status_filter != 'ALL':
            qs = qs.filter(status=status_filter.upper())
        return Response(
            {
                "count": qs.count(),
                "results": ReturnRequestSerializer(qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class AdminReturnDetailView(APIView):
    permission_classes = [IsAdminOrStaffUser]

    def patch(self, request, return_id):
        serializer = AdminReturnUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data['status']
        admin_notes = serializer.validated_data.get('admin_notes')

        rma = ReturnRequest.objects.select_related('order').filter(id=return_id).first()
        if not rma:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Return request not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        if rma.status in ('REFUNDED', 'REJECTED') and new_status != rma.status:
            return Response(
                {
                    "error": {
                        "code": "INVALID_RMA_TRANSITION",
                        "message": f"Cannot transition terminal return request from {rma.status} to {new_status}.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        order = rma.order
        if new_status == 'REFUNDED':
            if not rma.restocked_at and order.stock_reservation_id:
                restocked = ProductServiceClient.release_stock(
                    str(order.stock_reservation_id),
                    allow_restock_confirmed=True,
                )
                if not restocked:
                    return Response(
                        {
                            "error": {
                                "code": "RESTOCK_FAILED",
                                "message": "Unable to restock reserved inventory with product-service.",
                            }
                        },
                        status=status.HTTP_502_BAD_GATEWAY,
                    )
                rma.restocked_at = timezone.now()
                rma.save(update_fields=['restocked_at', 'updated_at'])

            if not rma.refunded_at and order.payment_status == 'PAID':
                refunded = PaymentServiceClient.refund_order(
                    str(order.id),
                    reason=f"RMA:{rma.id}",
                )
                if not refunded:
                    return Response(
                        {
                            "error": {
                                "code": "PAYMENT_REFUND_FAILED",
                                "message": "Unable to refund payment with payment-service.",
                            }
                        },
                        status=status.HTTP_502_BAD_GATEWAY,
                    )

        with transaction.atomic():
            locked_rma = (
                ReturnRequest.objects.select_for_update()
                .select_related('order')
                .filter(id=return_id)
                .first()
            )
            if not locked_rma:
                return Response(
                    {"error": {"code": "NOT_FOUND", "message": "Return request not found."}},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if locked_rma.status in ('REFUNDED', 'REJECTED') and new_status != locked_rma.status:
                return Response(
                    {
                        "error": {
                            "code": "INVALID_RMA_TRANSITION",
                            "message": f"Cannot transition terminal return request from {locked_rma.status} to {new_status}.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            locked_order = Order.objects.select_for_update().get(id=locked_rma.order_id)
            now = timezone.now()
            locked_rma.status = new_status
            update_fields = ['status', 'updated_at']
            if admin_notes is not None:
                locked_rma.admin_notes = admin_notes
                update_fields.append('admin_notes')

            if new_status == 'REFUNDED':
                if not locked_rma.refunded_at:
                    locked_rma.refunded_at = now
                    update_fields.append('refunded_at')
                if locked_order.payment_status == 'PAID':
                    locked_order.payment_status = 'REFUNDED'
                    locked_order.save(update_fields=['payment_status', 'updated_at'])
                enqueue_order_outbox_event(
                    locked_order,
                    'ORDER_REFUNDED',
                    subject=f'Refund Processed for Order {locked_order.order_number}',
                    message=f'Your return/refund for order {locked_order.order_number} has been processed.',
                )

            locked_rma.save(update_fields=update_fields)

        return Response(ReturnRequestSerializer(locked_rma).data, status=status.HTTP_200_OK)


class AdminCourierListCreateView(APIView):
    permission_classes = [IsAdminOrStaffUser]

    def get(self, request):
        qs = Courier.objects.prefetch_related('shipments__order').filter(is_active=True).order_by('courier_code')
        return Response(
            {
                "count": qs.count(),
                "results": CourierSerializer(qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = CourierSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        courier = serializer.save()
        return Response(CourierSerializer(courier).data, status=status.HTTP_201_CREATED)


class AdminDispatchAssignView(APIView):
    permission_classes = [IsAdminOrStaffUser]

    def post(self, request):
        serializer = DispatchAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order_number = serializer.validated_data['order_number'].strip()
        courier_id = serializer.validated_data['courier_id']
        now = timezone.now()

        with transaction.atomic():
            order = (
                Order.objects.select_for_update()
                .select_related('shipping_method')
                .filter(order_number=order_number)
                .first()
            )
            if not order:
                return Response(
                    {"error": {"code": "NOT_FOUND", "message": "Order not found."}},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if order.status in ('CANCELLED', 'DELIVERED'):
                return Response(
                    {
                        "error": {
                            "code": "INVALID_DISPATCH_STATE",
                            "message": f"Cannot assign courier to order in status {order.status}.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            courier = Courier.objects.filter(id=courier_id, is_active=True).first()
            if not courier:
                return Response(
                    {"error": {"code": "NOT_FOUND", "message": "Active courier not found."}},
                    status=status.HTTP_404_NOT_FOUND,
                )

            from apps.orders.fulfillment import FulfillmentService

            shipment = getattr(order, 'shipment', None)
            if not shipment:
                shipment = FulfillmentService.create_shipment_for_order(
                    order,
                    payment_method=order.payment_method or 'KHQR',
                )

            vehicle_desc = (
                f"{courier.vehicle_type.title()} ({courier.plate_number})"
                if courier.plate_number
                else courier.vehicle_type.title()
            )
            shipment.courier = courier
            shipment.driver_name = courier.name
            shipment.driver_phone = courier.phone
            shipment.vehicle_info = vehicle_desc
            shipment.current_lat = courier.current_lat
            shipment.current_lng = courier.current_lng
            shipment.status = 'OUT_FOR_DELIVERY'
            if not shipment.dispatched_at:
                shipment.dispatched_at = now
            shipment.save(
                update_fields=[
                    'courier',
                    'driver_name',
                    'driver_phone',
                    'vehicle_info',
                    'current_lat',
                    'current_lng',
                    'status',
                    'dispatched_at',
                    'updated_at',
                ]
            )

            old_status = order.status
            if old_status != 'SHIPPED':
                order.status = 'SHIPPED'
                order.save(update_fields=['status', 'updated_at'])
                OrderStatusHistory.objects.create(
                    order=order,
                    from_status=old_status,
                    to_status='SHIPPED',
                    notes=f'Assigned to courier {courier.name} ({courier.courier_code}).',
                )

            DeliveryTimelineEvent.objects.create(
                shipment=shipment,
                status='OUT_FOR_DELIVERY',
                title=f'Dispatched with {courier.name}',
                description=f'Courier {courier.courier_code} ({vehicle_desc}) assigned and en route.',
                location=shipment.destination_city,
                occurred_at=now,
            )

            enqueue_order_outbox_event(
                order,
                'ORDER_SHIPPED',
                subject=f'Order {order.order_number} Dispatched',
                message=f'Your order {order.order_number} is out for delivery with {courier.name} ({shipment.tracking_number}).',
                metadata={
                    'courier_code': courier.courier_code,
                    'courier_name': courier.name,
                    'tracking_number': shipment.tracking_number,
                },
            )

        return Response(
            {
                "order": AdminOrderDetailSerializer(order).data,
                "courier": CourierSerializer(courier).data,
                "shipment": AdminDeliveryShipmentSerializer(shipment).data,
            },
            status=status.HTTP_200_OK,
        )


