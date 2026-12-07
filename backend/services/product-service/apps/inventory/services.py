import datetime
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.catalog.models import ProductVariant
from apps.inventory.models import StockMovement, StockReservation


class ReservationNotFoundError(Exception):
    """Raised when a requested StockReservation record does not exist."""


class ReservationExpiredError(Exception):
    """Raised when attempting to extend a non-pending or expired reservation."""


class ReservationService:
    """Atomic, row-locked lifecycle operations for inventory stock reservations."""

    @staticmethod
    def _restore_reservation_stock(reservation: StockReservation, movement_type: str, note_prefix: str) -> None:
        items = sorted(reservation.items.select_related('variant').all(), key=lambda i: i.variant_id)
        for item in items:
            variant = ProductVariant.objects.select_for_update().get(id=item.variant_id)
            variant.stock += item.quantity
            variant.save(update_fields=['stock', 'updated_at'])

            StockMovement.objects.create(
                variant=variant,
                quantity_change=item.quantity,
                movement_type=movement_type,
                reference_id=str(reservation.id),
                balance_after=variant.stock,
                notes=f"{note_prefix} {reservation.id}",
            )

    @classmethod
    def release_reservation(cls, reservation_id, allow_restock_confirmed: bool = False) -> StockReservation:
        with transaction.atomic():
            try:
                reservation = StockReservation.objects.select_for_update().get(id=reservation_id)
            except StockReservation.DoesNotExist as exc:
                raise ReservationNotFoundError("Reservation not found.") from exc

            if reservation.status in ('RELEASED', 'EXPIRED'):
                return reservation

            if reservation.status == 'CONFIRMED' and not allow_restock_confirmed:
                raise ValidationError({
                    "error": {
                        "code": "RESERVATION_ALREADY_CONFIRMED",
                        "message": "Cannot release an already confirmed reservation.",
                    }
                })

            movement_type = 'RETURN' if reservation.status == 'CONFIRMED' else 'RELEASE'
            cls._restore_reservation_stock(
                reservation,
                movement_type=movement_type,
                note_prefix=f"{movement_type.capitalize()} reservation",
            )
            reservation.status = 'RELEASED'
            reservation.save(update_fields=['status', 'updated_at'])
            return reservation

    @classmethod
    def confirm_reservation(cls, reservation_id) -> StockReservation:
        with transaction.atomic():
            try:
                reservation = StockReservation.objects.select_for_update().get(id=reservation_id)
            except StockReservation.DoesNotExist as exc:
                raise ReservationNotFoundError("Reservation not found.") from exc

            if reservation.status == 'CONFIRMED':
                return reservation

            if reservation.status in ('RELEASED', 'EXPIRED'):
                raise ValidationError({
                    "error": {
                        "code": "RESERVATION_ALREADY_RELEASED",
                        "message": f"Cannot confirm reservation with status '{reservation.status}'.",
                    }
                })

            if reservation.expires_at and timezone.now() > reservation.expires_at:
                raise ValidationError({
                    "error": {
                        "code": "RESERVATION_EXPIRED",
                        "message": "Cannot confirm an expired reservation.",
                    }
                })

            reservation.status = 'CONFIRMED'
            reservation.save(update_fields=['status', 'updated_at'])

            for item in reservation.items.select_related('variant').all():
                StockMovement.objects.create(
                    variant=item.variant,
                    quantity_change=0,
                    movement_type='PURCHASE',
                    reference_id=str(reservation.id),
                    balance_after=item.variant.stock,
                    notes=f"Confirmed purchase for reservation {reservation.id}",
                )
            return reservation

    @classmethod
    def reap_expired_reservations(cls) -> list[str]:
        now = timezone.now()
        candidate_ids = list(
            StockReservation.objects.filter(
                status='PENDING',
                expires_at__lt=now,
            ).values_list('id', flat=True)
        )
        reaped_ids: list[str] = []

        for reservation_id in candidate_ids:
            with transaction.atomic():
                reservation = StockReservation.objects.select_for_update().get(id=reservation_id)
                if reservation.status != 'PENDING' or reservation.expires_at >= timezone.now():
                    continue

                cls._restore_reservation_stock(
                    reservation,
                    movement_type='RELEASE',
                    note_prefix="Auto-released expired reservation",
                )
                reservation.status = 'EXPIRED'
                reservation.save(update_fields=['status', 'updated_at'])
                reaped_ids.append(str(reservation.id))

        return reaped_ids

    @classmethod
    def extend_reservation(cls, reservation_id, ttl_minutes: int = 15) -> StockReservation:
        now = timezone.now()
        with transaction.atomic():
            try:
                reservation = StockReservation.objects.select_for_update().get(id=reservation_id)
            except StockReservation.DoesNotExist as exc:
                raise ReservationNotFoundError("Reservation not found.") from exc

            if reservation.status != 'PENDING' or (reservation.expires_at and reservation.expires_at <= now):
                raise ReservationExpiredError("Reservation is expired or no longer pending.")

            reservation.expires_at = now + datetime.timedelta(minutes=ttl_minutes)
            reservation.save(update_fields=['expires_at', 'updated_at'])
            return reservation
