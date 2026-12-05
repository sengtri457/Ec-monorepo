from rest_framework import serializers
from apps.notifications.models import Notification

class NotificationInputSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    order_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    order_number = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    channel = serializers.ChoiceField(choices=Notification.CHANNEL_CHOICES, default='TELEGRAM')
    event_type = serializers.CharField(max_length=40, required=False, allow_blank=True, default='')
    idempotency_key = serializers.CharField(max_length=128, required=False, allow_null=True, allow_blank=True, default=None)
    recipient = serializers.CharField(max_length=255)
    subject = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    message = serializers.CharField()
    metadata = serializers.JSONField(required=False, default=dict)


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            'id',
            'user_id',
            'order_id',
            'order_number',
            'channel',
            'event_type',
            'idempotency_key',
            'recipient',
            'subject',
            'message',
            'metadata',
            'status',
            'error_message',
            'retry_count',
            'sent_at',
            'is_read',
            'read_at',
            'created_at',
        ]
