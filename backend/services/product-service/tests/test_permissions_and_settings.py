import pytest
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_admin_permission_rejects_empty_internal_key(monkeypatch):
    monkeypatch.setenv("INTERNAL_SERVICE_KEY", "")
    client = APIClient()
    res = client.get("/api/v1/inventory/admin/", HTTP_X_INTERNAL_SERVICE_KEY="")
    assert res.status_code == status.HTTP_403_FORBIDDEN
