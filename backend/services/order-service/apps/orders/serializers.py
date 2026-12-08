from rest_framework import serializers
from apps.orders.models import (
    Order,
    OrderItem,
    ShippingMethod,
    OrderStatusHistory,
    DeliveryShipment,
    DeliveryTimelineEvent,
    ReturnRequest,
    Courier,
)

class ShippingMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShippingMethod
        fields = ['id', 'code', 'name', 'rate_usd', 'estimated_delivery_days']

class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            'id',
            'variant_id',
            'product_title',
            'product_thumbnail',
            'sku',
            'size',
            'color',
            'unit_price',
            'quantity',
            'line_total',
        ]

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    shipping_method = ShippingMethodSerializer(read_only=True)

    class Meta:
        model = Order
        fields = [
            'id',
            'order_number',
            'user_id',
            'guest_access_token',
            'stock_reservation_id',
            'customer_name',
            'customer_email',
            'customer_phone',
            'customer_telegram',
            'city_province',
            'khan_district',
            'sangkat_commune',
            'street_address',
            'landmark',
            'shipping_method',
            'shipping_cost',
            'subtotal',
            'tax',
            'total_usd',
            'total_khr',
            'status',
            'payment_status',
            'payment_method',
            'tracking_number',
            'order_notes',
            'items',
            'created_at',
        ]

class CheckoutItemInputSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    product_title = serializers.CharField(required=False, default='Product')
    product_thumbnail = serializers.CharField(required=False, allow_blank=True, default='')
    sku = serializers.CharField(required=False, default='SKU')
    size = serializers.CharField(required=False, allow_blank=True, default='')
    color = serializers.CharField(required=False, allow_blank=True, default='')
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=19.99)

class CheckoutInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=32)
    telegram = serializers.CharField(max_length=64, required=False, allow_blank=True)
    city_province = serializers.CharField(max_length=100)
    khan_district = serializers.CharField(max_length=100, required=False, allow_blank=True)
    sangkat_commune = serializers.CharField(max_length=100, required=False, allow_blank=True)
    street_address = serializers.CharField(max_length=255)
    landmark = serializers.CharField(max_length=255, required=False, allow_blank=True)
    shipping_method = serializers.CharField(max_length=40, default='phnom_penh_express')
    payment_method = serializers.CharField(max_length=20, default='KHQR')
    order_notes = serializers.CharField(required=False, allow_blank=True)
    items = CheckoutItemInputSerializer(many=True, required=False)

class OrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.STATUS_CHOICES, required=False)
    payment_status = serializers.ChoiceField(choices=Order.PAYMENT_STATUS_CHOICES, required=False)
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    changed_by_user_id = serializers.IntegerField(required=False, allow_null=True, default=None)

class DeliveryTimelineEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryTimelineEvent
        fields = ['id', 'status', 'title', 'description', 'location', 'occurred_at']

class DeliveryShipmentSerializer(serializers.ModelSerializer):
    timeline = DeliveryTimelineEventSerializer(many=True, read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    courier_id = serializers.UUIDField(source='courier.id', read_only=True, allow_null=True)
    courier_code = serializers.CharField(source='courier.courier_code', read_only=True, default='')

    class Meta:
        model = DeliveryShipment
        fields = [
            'id',
            'order_number',
            'tracking_number',
            'courier_id',
            'courier_code',
            'courier_name',
            'courier_phone',
            'driver_name',
            'driver_phone',
            'vehicle_info',
            'status',
            'shipping_method_code',
            'destination_city',
            'destination_address',
            'recipient_name',
            'recipient_phone',
            'origin_lat',
            'origin_lng',
            'dest_lat',
            'dest_lng',
            'current_lat',
            'current_lng',
            'heading',
            'speed',
            'estimated_delivery_at',
            'dispatched_at',
            'delivered_at',
            'delivery_otp',
            'proof_photo_url',
            'failure_reason',
            'timeline',
            'created_at',
            'updated_at',
        ]


class AdminDeliveryShipmentSerializer(DeliveryShipmentSerializer):
    """Full shipment payload including privileged courier token for admin and internal callers."""

    class Meta(DeliveryShipmentSerializer.Meta):
        fields = DeliveryShipmentSerializer.Meta.fields + ['rider_token']


class RiderDeliveryShipmentSerializer(DeliveryShipmentSerializer):
    """Courier-authorized shipment payload exposing drop-off contact details but omitting delivery_otp and rider_token."""

    class Meta(DeliveryShipmentSerializer.Meta):
        fields = [f for f in DeliveryShipmentSerializer.Meta.fields if f != 'delivery_otp']


class PublicDeliveryShipmentSerializer(serializers.ModelSerializer):
    """Sanitized shipment payload for unauthenticated tracking lookups (omits customer/driver PII)."""
    timeline = DeliveryTimelineEventSerializer(many=True, read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True)

    class Meta:
        model = DeliveryShipment
        fields = [
            'id',
            'order_number',
            'tracking_number',
            'courier_name',
            'courier_phone',
            'driver_name',
            'vehicle_info',
            'status',
            'shipping_method_code',
            'destination_city',
            'origin_lat',
            'origin_lng',
            'dest_lat',
            'dest_lng',
            'current_lat',
            'current_lng',
            'heading',
            'speed',
            'estimated_delivery_at',
            'dispatched_at',
            'delivered_at',
            'proof_photo_url',
            'failure_reason',
            'timeline',
            'created_at',
            'updated_at',
        ]


class RiderLocationUpdateSerializer(serializers.Serializer):
    latitude = serializers.FloatField(min_value=-90.0, max_value=90.0)
    longitude = serializers.FloatField(min_value=-180.0, max_value=180.0)
    heading = serializers.FloatField(required=False, allow_null=True, min_value=0.0, max_value=360.0)
    speed = serializers.FloatField(required=False, allow_null=True, min_value=0.0, max_value=300.0)


class RiderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=('PICKED_UP', 'OUT_FOR_DELIVERY', 'DELIVERED', 'FAILED_ATTEMPT')
    )
    delivery_otp = serializers.CharField(required=False, allow_blank=True, max_length=10)
    proof_photo_url = serializers.CharField(required=False, allow_blank=True, max_length=500)
    failure_reason = serializers.CharField(required=False, allow_blank=True, max_length=255)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500)

class AdminOrderListSerializer(serializers.ModelSerializer):
    items_count = serializers.IntegerField(source='items.count', read_only=True)
    shipping_method_name = serializers.CharField(source='shipping_method.name', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id',
            'order_number',
            'customer_name',
            'customer_email',
            'customer_phone',
            'city_province',
            'total_usd',
            'total_khr',
            'status',
            'payment_status',
            'payment_method',
            'shipping_method_name',
            'items_count',
            'created_at',
        ]

class OrderStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ['id', 'from_status', 'to_status', 'changed_by_user_id', 'notes', 'created_at']

class AdminOrderDetailSerializer(OrderSerializer):
    shipment = AdminDeliveryShipmentSerializer(read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ['shipment', 'status_history', 'updated_at']


class ReturnRequestCreateSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=3, max_length=1000)


class AdminReturnUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=('REQUESTED', 'APPROVED', 'RECEIVED', 'REFUNDED', 'REJECTED')
    )
    admin_notes = serializers.CharField(required=False, allow_blank=True, max_length=1000)


class CourierSerializer(serializers.ModelSerializer):
    active_shipment_count = serializers.SerializerMethodField()
    active_order_number = serializers.SerializerMethodField()
    active_tracking_number = serializers.SerializerMethodField()
    active_destination = serializers.SerializerMethodField()
    active_customer_name = serializers.SerializerMethodField()
    active_dest_lat = serializers.SerializerMethodField()
    active_dest_lng = serializers.SerializerMethodField()

    class Meta:
        model = Courier
        fields = [
            'id',
            'courier_code',
            'name',
            'phone',
            'vehicle_type',
            'plate_number',
            'current_lat',
            'current_lng',
            'battery_percent',
            'is_active',
            'active_shipment_count',
            'active_order_number',
            'active_tracking_number',
            'active_destination',
            'active_customer_name',
            'active_dest_lat',
            'active_dest_lng',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def _active_shipment(self, obj):
        if hasattr(obj, '_cached_active_shipment'):
            return obj._cached_active_shipment
        shipment = (
            obj.shipments.select_related('order')
            .filter(status__in=('PENDING_DISPATCH', 'PACKED', 'PICKED_UP', 'OUT_FOR_DELIVERY'))
            .order_by('-updated_at')
            .first()
        )
        obj._cached_active_shipment = shipment
        return shipment

    def get_active_shipment_count(self, obj) -> int:
        return obj.shipments.filter(
            status__in=('PENDING_DISPATCH', 'PACKED', 'PICKED_UP', 'OUT_FOR_DELIVERY')
        ).count()

    def get_active_order_number(self, obj) -> str | None:
        s = self._active_shipment(obj)
        return s.order.order_number if s else None

    def get_active_tracking_number(self, obj) -> str | None:
        s = self._active_shipment(obj)
        return s.tracking_number if s else None

    def get_active_destination(self, obj) -> str | None:
        s = self._active_shipment(obj)
        if not s:
            return None
        return s.destination_address or s.destination_city

    def get_active_customer_name(self, obj) -> str | None:
        s = self._active_shipment(obj)
        return s.recipient_name if s else None

    def get_active_dest_lat(self, obj) -> float | None:
        s = self._active_shipment(obj)
        return float(s.dest_lat) if s and s.dest_lat is not None else None

    def get_active_dest_lng(self, obj) -> float | None:
        s = self._active_shipment(obj)
        return float(s.dest_lng) if s and s.dest_lng is not None else None


class DispatchAssignSerializer(serializers.Serializer):
    order_number = serializers.CharField(max_length=50)
    courier_id = serializers.UUIDField()


class ReturnRequestSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    customer_name = serializers.CharField(source='order.customer_name', read_only=True)
    customer_email = serializers.CharField(source='order.customer_email', read_only=True)

    class Meta:
        model = ReturnRequest
        fields = [
            'id',
            'order',
            'order_number',
            'customer_name',
            'customer_email',
            'reason',
            'status',
            'refund_amount_usd',
            'admin_notes',
            'restocked_at',
            'refunded_at',
            'created_at',
            'updated_at',
        ]


