from decimal import Decimal
from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from apps.payments.models import Payment, PaymentTransaction

class CreatePaymentSerializer(serializers.Serializer):
    order_id = serializers.UUIDField()
    order_number = serializers.CharField(required=False, allow_blank=True, default='')
    payment_method = serializers.ChoiceField(choices=Payment.PAYMENT_METHOD_CHOICES, default='KHQR')
    amount_usd = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))
    amount_khr = serializers.IntegerField(required=False, default=0, min_value=0)

class PaymentDetailSerializer(serializers.ModelSerializer):
    is_expired = serializers.SerializerMethodField()
    merchant_name = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            'id',
            'order_id',
            'order_number',
            'payment_method',
            'amount_usd',
            'amount_khr',
            'status',
            'transaction_reference',
            'provider_reference',
            'khqr_payload',
            'khqr_md5',
            'merchant_name',
            'expires_at',
            'is_expired',
            'paid_at',
            'refunded_amount_usd',
            'refund_reference',
            'refunded_at',
            'created_at',
        ]

    def get_is_expired(self, obj) -> bool:
        if obj.status == 'EXPIRED':
            return True
        if obj.status == 'PENDING' and obj.expires_at:
            return timezone.now() >= obj.expires_at
        return False

    def get_merchant_name(self, obj) -> str:
        return getattr(settings, 'BAKONG_MERCHANT_NAME', 'Clothes Apparel Co')

class PaymentTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentTransaction
        fields = ['id', 'action', 'raw_data', 'created_at']
