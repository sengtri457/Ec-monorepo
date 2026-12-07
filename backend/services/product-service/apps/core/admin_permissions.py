import os
import jwt
from django.conf import settings
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.permissions import BasePermission
from apps.core.permissions import has_valid_internal_key


def decode_bearer_payload(request) -> dict | None:
    """Decode Bearer JWT payload if present, raising AuthenticationFailed on invalid tokens."""
    auth_header = request.headers.get('Authorization')
    if not auth_header:
        return None
    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != 'bearer':
        raise PermissionDenied("Invalid Authorization header format. Expected 'Bearer <token>'.")
    secret = os.environ.get('JWT_SECRET_KEY') or getattr(settings, 'JWT_SECRET_KEY', settings.SECRET_KEY)
    try:
        payload = jwt.decode(parts[1], secret, algorithms=['HS256'])
    except jwt.ExpiredSignatureError:
        raise AuthenticationFailed("Authentication token has expired.")
    except jwt.PyJWTError as exc:
        raise AuthenticationFailed(f"Invalid authentication token: {exc}")
    if payload.get('token_type') != 'access':
        raise AuthenticationFailed("Invalid token type: expected access token.")
    return payload


class IsAdminOrStaffUser(BasePermission):
    """
    Allows access only to authenticated staff or superuser accounts,
    verified via Authorization Bearer JWT, valid internal service key, or authenticated Django user.
    """

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if user and getattr(user, 'is_authenticated', False) and (
            getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False)
        ):
            return True

        if has_valid_internal_key(request):
            return True

        payload = decode_bearer_payload(request)
        if not payload:
            raise PermissionDenied("Authentication credentials were not provided.")

        if not (payload.get('is_staff', False) or payload.get('is_superuser', False)):
            raise PermissionDenied("Access restricted. Administrator privileges required.")

        request.admin_user_id = payload.get('user_id')
        request.admin_email = payload.get('email')
        return True
