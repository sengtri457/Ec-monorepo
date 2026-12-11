import base64
from dataclasses import dataclass
import datetime
from decimal import Decimal, InvalidOperation
import json
import os
import requests
from django.conf import settings
from django.utils import timezone


class BakongProviderError(Exception):
    """Raised when NBC Bakong OpenAPI cannot be reached or returns an invalid payload."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "BAKONG_PROVIDER_UNAVAILABLE",
        http_status: int | None = None,
        error_code: int | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.error_code = error_code


def _looks_like_jwt(token: str) -> bool:
    return token.count(".") == 2 and token.startswith("eyJ")


def _safe_json(resp) -> dict:
    try:
        parsed = resp.json()
    except Exception:
        return {}
    return parsed if isinstance(parsed, dict) else {}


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
    def _resolve_token(cls) -> tuple[str, str]:
        api_tok = (os.environ.get("BAKONG_API_TOKEN") or getattr(settings, "BAKONG_API_TOKEN", "")).strip()
        access_tok = (os.environ.get("BAKONG_ACCESS_TOKEN") or getattr(settings, "BAKONG_ACCESS_TOKEN", "")).strip()
        if api_tok and _looks_like_jwt(api_tok):
            return api_tok, "BAKONG_API_TOKEN"
        if access_tok and _looks_like_jwt(access_tok):
            return access_tok, "BAKONG_ACCESS_TOKEN"
        if api_tok:
            return api_tok, "BAKONG_API_TOKEN"
        if access_tok:
            return access_tok, "BAKONG_ACCESS_TOKEN"
        return "", ""

    @classmethod
    def _token(cls) -> str:
        return cls._resolve_token()[0]

    @classmethod
    def is_configured(cls) -> bool:
        return bool(cls._token())

    @classmethod
    def inspect_token_status(cls) -> dict:
        token, source = cls._resolve_token()
        if not token:
            return {
                "configured": False,
                "source": None,
                "status": "not_configured",
                "expires_at": None,
                "days_remaining": None,
            }
        if not _looks_like_jwt(token):
            return {
                "configured": True,
                "source": source,
                "status": "invalid_format",
                "expires_at": None,
                "days_remaining": None,
            }
        parts = token.split(".")
        try:
            payload_b64 = parts[1]
            payload_b64 += "=" * (-len(payload_b64) % 4)
            payload = json.loads(base64.urlsafe_b64decode(payload_b64.encode("ascii")).decode("utf-8"))
        except Exception:
            return {
                "configured": True,
                "source": source,
                "status": "invalid_format",
                "expires_at": None,
                "days_remaining": None,
            }
        if not isinstance(payload, dict):
            return {
                "configured": True,
                "source": source,
                "status": "invalid_format",
                "expires_at": None,
                "days_remaining": None,
            }

        exp = payload.get("exp")
        if isinstance(exp, (int, float)) and not isinstance(exp, bool):
            expires_at = datetime.datetime.fromtimestamp(exp, tz=datetime.timezone.utc)
            now = timezone.now()
            days_remaining = int((expires_at - now).total_seconds() // 86400)
            if expires_at <= now:
                token_status = "expired"
            elif days_remaining <= 7:
                token_status = "expiring_soon"
            else:
                token_status = "valid"
            return {
                "configured": True,
                "source": source,
                "status": token_status,
                "expires_at": expires_at.isoformat(),
                "days_remaining": days_remaining,
            }

        return {
            "configured": True,
            "source": source,
            "status": "valid",
            "expires_at": None,
            "days_remaining": None,
        }

    @classmethod
    def check_transaction_by_md5(
        cls,
        md5_hash: str,
        expected_amount: Decimal | None = None,
        expected_currency: str = "USD",
        expected_account_id: str | None = None,
        timeout: int = 8,
    ) -> BakongCheckResult:
        token = cls._token()
        if not token:
            raise BakongProviderError(
                "BAKONG_API_TOKEN is not configured.",
                code="BAKONG_AUTH_ERROR",
            )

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
            raise BakongProviderError(
                f"Bakong API network error: {exc}",
                code="BAKONG_UPSTREAM_ERROR",
            ) from exc

        if resp.status_code >= 400:
            body = _safe_json(resp)
            error_code = body.get("errorCode")
            resp_msg = str(body.get("responseMessage") or "").strip()
            detail_suffix = f" ({resp_msg})" if resp_msg else ""

            if resp.status_code == 401 or error_code == 6:
                raise BakongProviderError(
                    f"Bakong API auth error: HTTP {resp.status_code}{detail_suffix}",
                    code="BAKONG_AUTH_ERROR",
                    http_status=resp.status_code,
                    error_code=error_code,
                )
            if resp.status_code == 403:
                raise BakongProviderError(
                    f"Bakong API forbidden error: HTTP {resp.status_code}{detail_suffix}",
                    code="BAKONG_FORBIDDEN",
                    http_status=resp.status_code,
                    error_code=error_code,
                )
            if resp.status_code == 429 or error_code == 17:
                raise BakongProviderError(
                    f"Bakong API rate limit error: HTTP {resp.status_code}{detail_suffix}",
                    code="BAKONG_RATE_LIMITED",
                    http_status=resp.status_code,
                    error_code=error_code,
                )
            if resp.status_code >= 500:
                raise BakongProviderError(
                    f"Bakong API upstream error: HTTP {resp.status_code}{detail_suffix}",
                    code="BAKONG_UPSTREAM_ERROR",
                    http_status=resp.status_code,
                    error_code=error_code,
                )
            raise BakongProviderError(
                f"Bakong API HTTP error: HTTP {resp.status_code}{detail_suffix}",
                code="BAKONG_PROVIDER_UNAVAILABLE",
                http_status=resp.status_code,
                error_code=error_code,
            )

        try:
            body = resp.json()
        except ValueError as exc:
            raise BakongProviderError(
                "Bakong API returned non-JSON payload.",
                code="BAKONG_UPSTREAM_ERROR",
                http_status=resp.status_code,
            ) from exc

        if not isinstance(body, dict):
            raise BakongProviderError(
                "Bakong API returned unexpected payload.",
                code="BAKONG_UPSTREAM_ERROR",
                http_status=resp.status_code,
            )

        if body.get("responseCode") != 0 and body.get("errorCode") == 6:
            resp_msg = str(body.get("responseMessage") or "Unauthorized").strip()
            raise BakongProviderError(
                f"Bakong API auth error: {resp_msg}",
                code="BAKONG_AUTH_ERROR",
                http_status=resp.status_code,
                error_code=6,
            )

        if body.get("responseCode") != 0 and body.get("errorCode") == 17:
            resp_msg = str(body.get("responseMessage") or "Daily request limit exceeded").strip()
            raise BakongProviderError(
                f"Bakong API rate limit exceeded: {resp_msg}",
                code="BAKONG_RATE_LIMITED",
                http_status=resp.status_code,
                error_code=17,
            )

        if body.get("responseCode") != 0 or not isinstance(body.get("data"), dict):
            return BakongCheckResult(paid=False, raw_response=body)

        tx_data = body["data"]
        if expected_amount is not None and tx_data.get("amount") is not None:
            try:
                paid_amount = Decimal(str(tx_data["amount"]))
            except (InvalidOperation, ValueError):
                return BakongCheckResult(paid=False, raw_response=body)
            if abs(paid_amount - expected_amount) > Decimal("0.001"):
                return BakongCheckResult(paid=False, raw_response=body)

        tx_currency = str(tx_data.get("currency") or "").upper()
        if tx_currency and tx_currency != expected_currency.upper():
            return BakongCheckResult(paid=False, raw_response=body)

        tx_to_account = str(tx_data.get("toAccountId") or "").strip().lower()
        if expected_account_id and tx_to_account and tx_to_account != expected_account_id.strip().lower():
            return BakongCheckResult(paid=False, raw_response=body)

        provider_ref = str(tx_data.get("hash") or tx_data.get("externalRef") or md5_hash)[:150]
        return BakongCheckResult(paid=True, provider_reference=provider_ref, raw_response=body)

    @classmethod
    def renew_token(cls, email: str, timeout: int = 10) -> str:
        clean_email = (email or "").strip()
        if not clean_email:
            raise BakongProviderError(
                "Email is required to renew Bakong OpenAPI token.",
                code="BAKONG_PROVIDER_UNAVAILABLE",
            )

        url = f"{cls._base_url()}/renew_token"
        try:
            resp = requests.post(
                url,
                json={"email": clean_email},
                headers={"Content-Type": "application/json"},
                timeout=timeout,
            )
        except requests.RequestException as exc:
            raise BakongProviderError(
                f"Bakong renew_token network error: {exc}",
                code="BAKONG_UPSTREAM_ERROR",
            ) from exc

        body = _safe_json(resp)
        error_code = body.get("errorCode")
        resp_msg = str(body.get("responseMessage") or "").strip()
        if resp.status_code >= 400 or body.get("responseCode") != 0:
            raise BakongProviderError(
                f"Bakong renew_token failed (HTTP {resp.status_code}): {resp_msg or 'Unknown error'}",
                code="BAKONG_AUTH_ERROR" if resp.status_code == 401 or error_code == 6 else "BAKONG_PROVIDER_UNAVAILABLE",
                http_status=resp.status_code,
                error_code=error_code,
            )

        data = body.get("data")
        token = str(data.get("token") or "").strip() if isinstance(data, dict) else ""
        if not token:
            raise BakongProviderError(
                "Bakong renew_token succeeded but returned no token.",
                code="BAKONG_UPSTREAM_ERROR",
                http_status=resp.status_code,
            )
        return token
