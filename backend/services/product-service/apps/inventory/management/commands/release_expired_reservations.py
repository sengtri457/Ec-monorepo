from django.core.management.base import BaseCommand
from apps.inventory.services import ReservationService


class Command(BaseCommand):
    help = "Releases expired pending stock reservations back into available inventory."

    def handle(self, *args, **options):
        reaped_ids = ReservationService.reap_expired_reservations()
        if not reaped_ids:
            self.stdout.write(self.style.SUCCESS("No expired stock reservations to reap."))
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully reaped and restored stock for {len(reaped_ids)} expired reservation(s)."
            )
        )
