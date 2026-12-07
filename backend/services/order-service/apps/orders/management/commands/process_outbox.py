import datetime
import logging
import requests
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from apps.orders.client import NOTIFICATION_SERVICE_URL, get_internal_headers
from apps.orders.models import OrderOutboxEvent

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5


class Command(BaseCommand):
    help = 'Processes pending transactional OrderOutboxEvent records with exponential backoff.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=100, help='Maximum events to process per run')

    def handle(self, *args, **options):
        limit = max(1, min(options.get('limit', 100), 500))
        now = timezone.now()
        url = f"{NOTIFICATION_SERVICE_URL.rstrip('/')}/internal/notifications/"

        event_ids = list(
            OrderOutboxEvent.objects.filter(status='PENDING')
            .filter(Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=now))
            .order_by('created_at')
            .values_list('id', flat=True)[:limit]
        )

        sent_count = 0
        failed_count = 0
        for event_id in event_ids:
            with transaction.atomic():
                event = OrderOutboxEvent.objects.select_for_update().filter(id=event_id, status='PENDING').first()
                if not event:
                    continue

                payload = dict(event.payload or {})
                payload.setdefault('idempotency_key', f"outbox:{event.id}")

                event.attempts += 1
                try:
                    response = requests.post(
                        url,
                        json=payload,
                        headers=get_internal_headers(),
                        timeout=5,
                    )
                    if response.status_code in (200, 201):
                        event.status = 'SENT'
                        event.last_error = ''
                        event.next_retry_at = None
                        sent_count += 1
                    else:
                        raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")
                except Exception as exc:
                    event.last_error = str(exc)[:1000]
                    if event.attempts >= MAX_ATTEMPTS:
                        event.status = 'FAILED'
                        event.next_retry_at = None
                        failed_count += 1
                    else:
                        backoff_minutes = 2 ** event.attempts
                        event.next_retry_at = timezone.now() + datetime.timedelta(minutes=backoff_minutes)

                event.save(update_fields=['attempts', 'status', 'next_retry_at', 'last_error', 'updated_at'])

        self.stdout.write(
            self.style.SUCCESS(
                f"Outbox processed: {sent_count} sent, {len(event_ids) - sent_count - failed_count} rescheduled, {failed_count} failed."
            )
        )
