from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import os
import requests
from django.conf import settings


class BakongProviderError(Exception):
    """Raised when NBC Bakong OpenAPI cannot be reached or returns an invalid payload."""


@dataclass(frozen=True)
class BakongCheckResult:
    paid: bool
    provider_reference: str = ""
    raw_response: dict | None = None


class BakongOpenAPIProvider:
    @classmethod
    def _base_url(cls) -> str:
        raw = os.environ.get("BAKONG_API_URL") or getattr(
            settings, "BAKONG_API_URL", "https://api-bakong.nbc.gov.kh/v1/"
        )
        return raw.rstrip("/")

    @classmethod
    def _token(cls) -> str:
        return (os.environ.get("BAKONG_API_TOKEN") or getattr(settings, "BAKONG_API_TOKEN", "")).strip()

    @classmethod
    def is_configured(cls) -> bool:
        return bool(cls._token())

    @classmethod
    def check_transaction_by_md5(
        cls,
        md5_hash: str,
        expected_amount: Decimal | None = None,
        expected_currency: str = "USD",
        timeout: int = 8,
    ) -> BakongCheckResult:
        token = cls._token()
        if not token:
            raise BakongProviderError("BAKONG_API_TOKEN is not configured.")

        url = f"{cls._base_url()}/check_transaction_by_md5"
        try:
            resp = requests.post(
                url,
                json={"md5": md5_hash},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=timeout,
            )
        except requests.RequestException as exc:
            raise BakongProviderError(f"Bakong API network error: {exc}") from exc

        if resp.status_code in (401, 403, 429):
            raise BakongProviderError(f"Bakong API auth/rate error: HTTP {resp.status_code}")
        if resp.status_code >= 500:
            raise BakongProviderError(f"Bakong API upstream error: HTTP {resp.status_code}")

        try:
            body = resp.json()
        except ValueError as exc:
            raise BakongProviderError("Bakong API returned non-JSON payload.") from exc

        if body.get("responseCode") != 0 or not isinstance(body.get("data"), dict):
            return BakongCheckResult(paid=False, raw_response=body)

        tx_data = body["data"]
        if expected_amount is not None and tx_data.get("amount") is not None:
            try:
                paid_amount = Decimal(str(tx_data["amount"]))
            except (InvalidOperation, ValueError):
                return BakongCheckResult(paid=False, raw_response=body)
            if abs(paid_amount - expected_amount) > Decimal("0.01"):
                return BakongCheckResult(paid=False, raw_response=body)

        tx_currency = str(tx_data.get("currency") or "").upper()
        if tx_currency and tx_currency != expected_currency.upper():
            return BakongCheckResult(paid=False, raw_response=body)

        provider_ref = str(tx_data.get("hash") or tx_data.get("externalRef") or md5_hash)[:150]
        return BakongCheckResult(paid=True, provider_reference=provider_ref, raw_response=body)
