import pytest
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_admin_permission_rejects_empty_internal_key(monkeypatch):
    monkeypatch.setenv("INTERNAL_SERVICE_KEY", "")
    client = APIClient()
    res = client.get("/api/v1/orders/admin/", HTTP_X_INTERNAL_SERVICE_KEY="")
    assert res.status_code == status.HTTP_403_FORBIDDEN


def test_cors_preflight_allows_order_and_rider_tokens():
    from django.test import Client
    client = Client()
    res = client.options(
        "/api/v1/orders/checkout/",
        HTTP_ORIGIN="http://localhost:3000",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,authorization,x-order-token,x-session-key,x-rider-token",
    )
    assert res.status_code == 200
    allow_headers = res.headers.get("Access-Control-Allow-Headers", "").lower()
    assert "x-order-token" in allow_headers
    assert "x-session-key" in allow_headers
    assert "x-rider-token" in allow_headers


def test_admin_orders_rejects_refresh_token_as_bearer(db):
    import jwt
    from django.conf import settings

    secret = getattr(settings, "JWT_SECRET_KEY", settings.SECRET_KEY)
    refresh_token = jwt.encode(
        {"user_id": 1, "is_staff": True, "token_type": "refresh"},
        secret,
        algorithm="HS256",
    )
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh_token}")
    resp = client.get("/api/v1/orders/admin/")
    assert resp.status_code in (401, 403)


def test_cart_ignores_refresh_token_as_bearer(db):
    import jwt
    from django.conf import settings

    secret = getattr(settings, "JWT_SECRET_KEY", settings.SECRET_KEY)
    refresh_token = jwt.encode(
        {"user_id": 4242, "token_type": "refresh"},
        secret,
        algorithm="HS256",
    )
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh_token}")
    resp = client.get("/api/v1/cart/")
    assert resp.status_code == 200
    assert resp.json().get("user_id") is None


def test_response_echoes_x_request_id_header(db):
    client = APIClient()
    resp = client.get("/health/", HTTP_X_REQUEST_ID="req-final-demo-123")
    assert resp.status_code == 200
    assert resp["X-Request-ID"] == "req-final-demo-123"
