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
