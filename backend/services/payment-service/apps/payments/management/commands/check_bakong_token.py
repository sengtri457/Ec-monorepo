from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from apps.payments.providers import BakongOpenAPIProvider, BakongProviderError


class Command(BaseCommand):
    help = "Inspect Bakong OpenAPI token configuration/expiry, probe live auth, or renew a 90-day token."

    def add_arguments(self, parser):
        parser.add_argument(
            "--probe",
            action="store_true",
            help="Send a lightweight check_transaction_by_md5 call to NBC Bakong to verify live Bearer auth.",
        )
        parser.add_argument(
            "--renew-email",
            type=str,
            default="",
            help="Registered Bakong OpenAPI email address to request a fresh JWT via POST /v1/renew_token.",
        )

    def handle(self, *args, **options):
        renew_email = (options.get("renew_email") or "").strip()
        if renew_email:
            try:
                new_token = BakongOpenAPIProvider.renew_token(renew_email)
            except BakongProviderError as exc:
                raise CommandError(f"Bakong token renewal failed [{exc.code}]: {exc}") from exc
            self.stdout.write(
                f"Renewed Bakong token for {renew_email} (length={len(new_token)}). "
                "Update BAKONG_API_TOKEN in infrastructure/docker/.env and recreate payment-service:\n"
                f"BAKONG_API_TOKEN={new_token}"
            )
            return

        token_info = BakongOpenAPIProvider.inspect_token_status()
        base_url = BakongOpenAPIProvider._base_url()
        account_id = getattr(settings, "BAKONG_ACCOUNT_ID", "")
        self.stdout.write(f"BAKONG_API_URL={base_url}")
        self.stdout.write(f"BAKONG_ACCOUNT_ID={account_id}")
        self.stdout.write(
            f"status={token_info['status']} configured={token_info['configured']} "
            f"source={token_info['source']} expires_at={token_info['expires_at']} days_remaining={token_info['days_remaining']}"
        )

        if token_info["status"] in ("invalid_format", "expired"):
            raise CommandError(f"Bakong token is {token_info['status']}.")

        if options.get("probe"):
            if not token_info["configured"]:
                raise CommandError("Cannot probe Bakong OpenAPI: BAKONG_API_TOKEN is not configured.")
            try:
                BakongOpenAPIProvider.check_transaction_by_md5("0" * 32)
            except BakongProviderError as exc:
                raise CommandError(f"Bakong live probe failed [{exc.code}]: {exc}") from exc
            self.stdout.write("Live Bakong OpenAPI auth probe succeeded.")
