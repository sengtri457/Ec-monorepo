import importlib
import config.settings as settings_module


def test_settings_uses_sqlite_during_pytest_even_with_postgres_env(monkeypatch):
    monkeypatch.setenv("DB_ENGINE", "django.db.backends.postgresql")
    monkeypatch.setenv("DB_HOST", "postgres")
    monkeypatch.setenv("DB_USER", "notification_user")
    monkeypatch.setenv("DB_PASSWORD", "notification_password")

    reloaded = importlib.reload(settings_module)
    try:
        assert reloaded.DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3"
    finally:
        monkeypatch.undo()
        importlib.reload(settings_module)
