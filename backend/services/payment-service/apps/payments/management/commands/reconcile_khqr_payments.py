import datetime
import logging
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone
from apps.payments.client import OrderServiceClient, OrderServiceUnavailableError
from apps.payments.models import Payment, PaymentTransaction
from apps.payments.providers import BakongOpenAPIProvider, BakongProviderError
from apps.payments.views import _complete_payment_and_notify

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Reconcile pending and recently-expired Bakong KHQR payments against NBC Bakong OpenAPI."

    def add_arguments(self, parser):
        parser.add_argument(
            "--grace-minutes",
            type=int,
            default=15,
            help="Also re-check EXPIRED KHQR payments whose expires_at fell within this grace window (once after expiry).",
        )
        parser.add_argument(
            "--min-interval-seconds",
            type=int,
            default=60,
            help="Minimum seconds between background checks for the same PENDING KHQR payment.",
        )
        parser.add_argument(
            "--max-age-minutes",
            type=int,
            default=120,
            help="Skip stale PENDING KHQR payments older than this many minutes (0 disables age filtering).",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=50,
            help="Maximum number of open KHQR payments to evaluate per run.",
        )

    def handle(self, *args, **options):
        if not BakongOpenAPIProvider.is_configured():
            self.stdout.write("KHQR reconciliation skipped: BAKONG_API_TOKEN is not configured.")
            return

        grace_minutes = max(0, int(options.get("grace_minutes") or 15))
        min_interval_seconds = max(0, int(options["min_interval_seconds"]) if options.get("min_interval_seconds") is not None else 60)
        max_age_minutes = max(0, int(options["max_age_minutes"]) if options.get("max_age_minutes") is not None else 120)
        limit = max(1, int(options.get("limit") or 50))
        now = timezone.now()
        grace_cutoff = now - datetime.timedelta(minutes=grace_minutes)
        min_interval = datetime.timedelta(seconds=min_interval_seconds)
        expected_account = getattr(settings, "BAKONG_ACCOUNT_ID", "")

        pending_q = Q(status="PENDING")
        if max_age_minutes > 0:
            pending_q &= Q(created_at__gte=now - datetime.timedelta(minutes=max_age_minutes))

        expired_q = Q(status="EXPIRED", expires_at__gte=grace_cutoff)
        candidates = list(
            Payment.objects.filter(payment_method="KHQR")
            .filter(pending_q | expired_q)
            .exclude(khqr_md5="")
            .order_by("created_at")[:limit]
        )

        checked = 0
        settled = 0
        expired = 0
        errors = 0

        for payment in candidates:
            is_overdue_pending = payment.status == "PENDING" and (
                (payment.expires_at is not None and now >= payment.expires_at)
                or (payment.expires_at is None and payment.created_at < now - datetime.timedelta(minutes=15))
            )

            if payment.status == "EXPIRED":
                # Check recently-expired payments at most once after expiry to avoid draining daily quota.
                already_checked_post_expiry = (
                    payment.last_checked_at is not None
                    and payment.expires_at is not None
                    and payment.last_checked_at >= payment.expires_at
                )
                if already_checked_post_expiry:
                    continue
            elif not is_overdue_pending and payment.last_checked_at is not None and (now - payment.last_checked_at) < min_interval:
                continue

            checked += 1
            payment.last_checked_at = timezone.now()
            payment.save(update_fields=["last_checked_at"])

            try:
                check_result = BakongOpenAPIProvider.check_transaction_by_md5(
                    payment.khqr_md5,
                    expected_amount=payment.amount_usd,
                    expected_currency="USD",
                    expected_account_id=expected_account,
                )
            except BakongProviderError as exc:
                errors += 1
                logger.warning("Bakong reconciler failed for payment %s [%s]: %s", payment.id, exc.code, exc)
                if exc.code in ("BAKONG_AUTH_ERROR", "BAKONG_RATE_LIMITED"):
                    self.stderr.write(f"Stopping reconciliation early due to {exc.code}: {exc}")
                    break
                continue

            if check_result.paid:
                try:
                    order_summary = OrderServiceClient.get_order_summary(str(payment.order_id))
                except OrderServiceUnavailableError as exc:
                    errors += 1
                    logger.warning("Order summary lookup failed during reconciliation for %s: %s", payment.id, exc)
                    continue

                if order_summary and (order_summary.get("status") or "").upper() == "CANCELLED":
                    logger.warning("Payment %s paid in Bakong after order %s was cancelled.", payment.id, payment.order_number)
                    if not payment.transactions.filter(action="BAKONG_PAID_AFTER_CANCEL").exists():
                        PaymentTransaction.objects.create(
                            payment=payment,
                            action="BAKONG_PAID_AFTER_CANCEL",
                            raw_data=check_result.raw_response or {"md5": payment.khqr_md5},
                        )
                    continue

                _, _, sync_error = _complete_payment_and_notify(
                    payment.id,
                    "BAKONG_RECONCILER_VERIFIED",
                    check_result.raw_response or {"md5": payment.khqr_md5},
                    provider_reference=check_result.provider_reference,
                    allow_re_reserve=True,
                )
                if sync_error:
                    errors += 1
                    logger.warning("Failed to notify order-service after settling payment %s: %s", payment.id, sync_error)
                else:
                    settled += 1
                continue

            if is_overdue_pending:
                payment.status = "EXPIRED"
                payment.save(update_fields=["status"])
                expired += 1

        self.stdout.write(
            f"KHQR reconciliation complete: {checked} checked, {settled} settled, {expired} expired, {errors} errors."
        )
