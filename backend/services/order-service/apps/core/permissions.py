import hmac
import os
from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission


def has_valid_internal_key(request) -> bool:
    """Validate X-Internal-Service-Key in constant time, rejecting empty keys."""
    expected_key = os.environ.get('INTERNAL_SERVICE_KEY')
    if expected_key is None:
        expected_key = getattr(settings, 'INTERNAL_SERVICE_KEY', '')
    received_key = request.headers.get('X-Internal-Service-Key', '')
    return bool(expected_key and received_key and hmac.compare_digest(received_key, expected_key))


class IsInternalService(BasePermission):
    """Restricts access strictly to internal microservices presenting valid X-Internal-Service-Key."""

    def has_permission(self, request, view):
        if not has_valid_internal_key(request):
            raise PermissionDenied("Access to internal endpoint requires valid X-Internal-Service-Key.")
        return True
