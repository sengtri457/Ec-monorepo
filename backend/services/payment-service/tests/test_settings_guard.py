import importlib
import config.settings as settings_module


def test_settings_uses_sqlite_during_pytest_even_with_postgres_env(monkeypatch):
    monkeypatch.setenv("DB_ENGINE", "django.db.backends.postgresql")
    monkeypatch.setenv("DB_HOST", "postgres")
    monkeypatch.setenv("DB_USER", "payment_user")
    monkeypatch.setenv("DB_PASSWORD", "payment_password")

    reloaded = importlib.reload(settings_module)
    try:
        assert reloaded.DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3"
    finally:
        monkeypatch.undo()
        importlib.reload(settings_module)


def test_cors_preflight_allows_x_order_token_header():
    from django.test import Client
    client = Client()
    res = client.options(
        "/api/v1/payments/",
        HTTP_ORIGIN="http://localhost:3000",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,authorization,x-order-token",
    )
    assert res.status_code == 200
    allow_headers = res.headers.get("Access-Control-Allow-Headers", "").lower()
    assert "x-order-token" in allow_headers
