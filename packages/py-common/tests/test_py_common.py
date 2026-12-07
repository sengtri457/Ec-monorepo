from decimal import Decimal
from types import SimpleNamespace
import jwt
import pytest
from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from py_common.auth import generate_jwt_tokens, decode_jwt_token
from py_common.khqr import crc16_ccitt, format_tlv, get_acquiring_bank, generate_khqr_payload
from py_common.permissions import IsInternalService

if not settings.configured:
    settings.configure(SECRET_KEY="test-django-secret")


def test_jwt_roundtrip_and_type_validation():
    signing_key = "test-signing-key-" * 3  # gitleaks:allow
    tokens = generate_jwt_tokens(
        user_id=42,
        email="qa@clothes.ec",
        username="qa_user",
        secret_key=signing_key,
    )
    access_payload = decode_jwt_token(
        tokens["access"],
        signing_key,
        expected_type="access",
    )
    assert access_payload["user_id"] == 42
    assert access_payload["email"] == "qa@clothes.ec"

    with pytest.raises(ValueError, match="Invalid token type"):
        decode_jwt_token(
            tokens["refresh"],
            signing_key,
            expected_type="access",
        )


def test_khqr_crc16_tlv_and_payload_checksum():
    assert crc16_ccitt("123456789") == "29B1"
    assert format_tlv("00", "01") == "000201"
    assert get_acquiring_bank("shop@abaa") == "ABA Bank"
    assert get_acquiring_bank("shop@unknown") == "Bakong"

    payload = generate_khqr_payload(
        bakong_account_id="clothes@abaa",
        merchant_name="Clothes Apparel Co",
        merchant_city="Phnom Penh",
        amount=Decimal("19.99"),
        currency="USD",
        bill_number="CLO-2026-01",
    )
    assert payload.startswith("000201010212")
    assert "5303840" in payload
    assert "540519.99" in payload
    assert "5802KH" in payload
    assert crc16_ccitt(payload[:-4]) == payload[-4:]


def test_decode_jwt_requires_token_type_claim():
    signing_key = "test-signing-key-" * 3  # gitleaks:allow
    typeless_token = jwt.encode({"user_id": 7}, signing_key, algorithm="HS256")
    with pytest.raises(ValueError, match="Invalid token type"):
        decode_jwt_token(typeless_token, signing_key, expected_type="access")


def test_is_internal_service_fails_closed_without_configured_key(monkeypatch):
    monkeypatch.delenv("INTERNAL_SERVICE_KEY", raising=False)
    perm = IsInternalService()
    req = SimpleNamespace(headers={"X-Internal-Service-Key": "ec-internal-shared-secret-key-2026"})
    with pytest.raises(PermissionDenied):
        perm.has_permission(req, None)

    monkeypatch.setenv("INTERNAL_SERVICE_KEY", "custom-runtime-key")
    valid_req = SimpleNamespace(headers={"X-Internal-Service-Key": "custom-runtime-key"})
    assert perm.has_permission(valid_req, None) is True


def test_khqr_matches_payment_service_tag29_and_tag99():
    from decimal import Decimal
    from py_common.khqr import generate_khqr_payload, generate_khqr_md5

    payload = generate_khqr_payload(
        bakong_account_id="clothes@abaa",
        merchant_name="Clothes Apparel Co",
        merchant_city="Phnom Penh",
        amount=Decimal("25.50"),
        currency="USD",
        bill_number="CLO-20261205-TEST",
        expiration_minutes=15,
        timestamp_ms=1764900000000,
    )
    assert "52045999" in payload
    assert "9934" in payload
    assert len(generate_khqr_md5(payload)) == 32
