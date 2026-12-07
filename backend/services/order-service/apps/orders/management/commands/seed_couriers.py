from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.orders.models import Courier

DEMO_COURIERS = [
    {
        'courier_code': 'CR-082',
        'name': 'Sokha Dara',
        'phone': '+855 12 882 082',
        'vehicle_type': 'SCOOTER',
        'plate_number': '1K-4821',
        'current_lat': Decimal('11.576100'),
        'current_lng': Decimal('104.898800'),
        'battery_percent': 92,
        'is_active': True,
    },
    {
        'courier_code': 'CR-104',
        'name': 'Vannak Rith',
        'phone': '+855 12 882 104',
        'vehicle_type': 'SCOOTER',
        'plate_number': '1M-2104',
        'current_lat': Decimal('11.556400'),
        'current_lng': Decimal('104.928200'),
        'battery_percent': 84,
        'is_active': True,
    },
    {
        'courier_code': 'CR-219',
        'name': 'Borey Chann',
        'phone': '+855 12 882 219',
        'vehicle_type': 'VAN',
        'plate_number': '2B-9219',
        'current_lat': Decimal('11.544900'),
        'current_lng': Decimal('104.892200'),
        'battery_percent': 96,
        'is_active': True,
    },
    {
        'courier_code': 'CR-305',
        'name': 'Kosal Pich',
        'phone': '+855 12 882 305',
        'vehicle_type': 'SCOOTER',
        'plate_number': '1P-7305',
        'current_lat': Decimal('11.568200'),
        'current_lng': Decimal('104.916500'),
        'battery_percent': 78,
        'is_active': True,
    },
    {
        'courier_code': 'CR-412',
        'name': 'Sovann Ly',
        'phone': '+855 12 882 412',
        'vehicle_type': 'VAN',
        'plate_number': '2D-4412',
        'current_lat': Decimal('11.589100'),
        'current_lng': Decimal('104.909400'),
        'battery_percent': 89,
        'is_active': True,
    },
]


class Command(BaseCommand):
    help = 'Seeds Phnom Penh courier fleet records idempotently.'

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        for row in DEMO_COURIERS:
            _, created = Courier.objects.update_or_create(
                courier_code=row['courier_code'],
                defaults=row,
            )
            if created:
                created_count += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(DEMO_COURIERS)} couriers ({created_count} newly created)."
            )
        )
