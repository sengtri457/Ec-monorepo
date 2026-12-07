import datetime
import hashlib
import logging
import os
import secrets
import requests
from django.conf import settings
from rest_framework import generics, status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection, transaction
from django.utils import timezone
from apps.accounts.models import User, CustomerAddress, PasswordResetToken
from apps.accounts.serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    RefreshTokenSerializer,
    GoogleAuthSerializer,
    UserDetailSerializer,
    CustomerAddressSerializer,
    ChangePasswordSerializer,
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
)
from apps.accounts.authentication import generate_tokens_for_user

logger = logging.getLogger(__name__)


class IsSelfOrAdmin(permissions.BasePermission):
    """Allow profile access only to the owner of the user record or staff/superusers."""

    def has_object_permission(self, request, view, obj):
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        return bool(user.is_staff or user.is_superuser or obj.id == user.id)


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        db_status = "healthy"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception as exc:
            logger.exception("User service health check database error")
            db_status = f"unhealthy: {exc}" if settings.DEBUG else "unhealthy"

        return Response({
            "service": "user-service",
            "status": "healthy" if db_status == "healthy" else "degraded",
            "database": db_status,
            "timestamp": timezone.now().isoformat()
        }, status=status.HTTP_200_OK if db_status == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE)

class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = UserRegistrationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        tokens = generate_tokens_for_user(user)
        user_data = UserDetailSerializer(user).data
        return Response({
            "message": "User registered successfully.",
            "user": user_data,
            "tokens": tokens
        }, status=status.HTTP_201_CREATED)

class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        tokens = generate_tokens_for_user(user)
        user_data = UserDetailSerializer(user).data
        return Response({
            "message": "Login successful.",
            "user": user_data,
            "tokens": tokens
        }, status=status.HTTP_200_OK)

class AdminLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        if not (user.is_staff or user.is_superuser):
            return Response({
                "error": {
                    "code": "FORBIDDEN",
                    "message": "Access restricted. Administrator privileges required."
                }
            }, status=status.HTTP_403_FORBIDDEN)

        tokens = generate_tokens_for_user(user)
        user_data = UserDetailSerializer(user).data
        return Response({
            "message": "Admin login successful.",
            "user": user_data,
            "tokens": tokens
        }, status=status.HTTP_200_OK)

class GoogleAuthView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = GoogleAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        code = serializer.validated_data.get('code')
        redirect_uri = serializer.validated_data.get('redirect_uri') or 'http://localhost:3000/auth/callback/google'
        id_token_str = serializer.validated_data.get('id_token')
        email = ''
        name = ''

        client_id = (os.environ.get('GOOGLE_CLIENT_ID') or getattr(settings, 'GOOGLE_CLIENT_ID', '')).strip()
        client_secret = (os.environ.get('GOOGLE_CLIENT_SECRET') or getattr(settings, 'GOOGLE_CLIENT_SECRET', '')).strip()

        # If authorization code is provided, exchange it with Google using client credentials
        if code:
            if not client_id or not client_secret:
                return Response(
                    {"error": "Google OAuth is not properly configured on the server (missing client credentials)."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

            try:
                token_resp = requests.post(
                    'https://oauth2.googleapis.com/token',
                    data={
                        'code': code,
                        'client_id': client_id,
                        'client_secret': client_secret,
                        'redirect_uri': redirect_uri,
                        'grant_type': 'authorization_code',
                    },
                    timeout=10
                )
            except requests.RequestException as exc:
                logger.warning("Connection error to Google OAuth token endpoint: %s", exc)
                return Response(
                    {"error": "Failed to contact Google OAuth servers."},
                    status=status.HTTP_502_BAD_GATEWAY
                )

            if not token_resp.ok:
                logger.warning("Google token exchange rejected (%s)", token_resp.status_code)
                return Response(
                    {"error": "Google authorization failed."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            token_data = token_resp.json()
            access_token = token_data.get('access_token')
            if not access_token:
                return Response(
                    {"error": "No access token received from Google."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                userinfo_resp = requests.get(
                    'https://www.googleapis.com/oauth2/v3/userinfo',
                    headers={'Authorization': f'Bearer {access_token}'},
                    timeout=10
                )
            except requests.RequestException as exc:
                logger.warning("Connection error to Google UserInfo endpoint: %s", exc)
                return Response(
                    {"error": "Failed to fetch user profile from Google."},
                    status=status.HTTP_502_BAD_GATEWAY
                )

            if not userinfo_resp.ok:
                logger.warning("Google userinfo rejected (%s)", userinfo_resp.status_code)
                return Response(
                    {"error": "Failed to fetch user profile from Google."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            userinfo = userinfo_resp.json()
            if not userinfo.get('email_verified'):
                return Response(
                    {"error": "Google account email is not verified."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            email = (userinfo.get('email') or '').strip().lower()
            name = (userinfo.get('name') or f"{userinfo.get('given_name', '')} {userinfo.get('family_name', '')}").strip()

        elif id_token_str:
            if not client_id:
                return Response(
                    {"error": "Google OAuth client ID is not configured on the server."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            try:
                verify_resp = requests.get(
                    'https://oauth2.googleapis.com/tokeninfo',
                    params={'id_token': id_token_str},
                    timeout=10
                )
            except requests.RequestException as exc:
                logger.warning("Connection error verifying Google ID token: %s", exc)
                return Response(
                    {"error": "Failed to verify Google ID token."},
                    status=status.HTTP_502_BAD_GATEWAY
                )

            if not verify_resp.ok:
                return Response(
                    {"error": "Invalid Google ID token."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            info = verify_resp.json()
            if info.get('aud') != client_id:
                return Response(
                    {"error": "Google ID token audience mismatch."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if str(info.get('email_verified', '')).lower() != 'true':
                return Response(
                    {"error": "Google account email is not verified."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            email = (info.get('email') or '').strip().lower()
            name = (info.get('name') or '').strip()

        if not email:
            return Response(
                {"error": "No verified email address could be retrieved from Google."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not name:
            name = email.split('@')[0]

        name_parts = name.split()
        first_name = name_parts[0] if name_parts else email.split('@')[0]
        last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""

        user = User.objects.filter(email=email).first()
        if user and not user.is_active:
            return Response(
                {"error": "Account is disabled."},
                status=status.HTTP_403_FORBIDDEN
            )
        is_new = False
        if not user:
            username = email.split('@')[0].replace('.', '_').replace('-', '_')
            base_username = username
            counter = 1
            while User.objects.filter(username=username).exists():
                username = f"{base_username}_{counter}"
                counter += 1

            user = User.objects.create(
                email=email,
                username=username,
                first_name=first_name,
                last_name=last_name,
                is_active=True
            )
            user.set_unusable_password()
            user.save()
            is_new = True
        else:
            if not user.first_name and first_name:
                user.first_name = first_name
            if not user.last_name and last_name:
                user.last_name = last_name
            user.save()

        tokens = generate_tokens_for_user(user)
        user_data = UserDetailSerializer(user).data
        return Response({
            "message": "Google authentication successful.",
            "is_new": is_new,
            "user": user_data,
            "tokens": tokens
        }, status=status.HTTP_201_CREATED if is_new else status.HTTP_200_OK)

class RefreshTokenView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RefreshTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        tokens = generate_tokens_for_user(user)
        return Response({
            "access": tokens['access']
        }, status=status.HTTP_200_OK)

class CurrentUserView(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserDetailSerializer

    def get_object(self):
        return self.request.user

class UserDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated, IsSelfOrAdmin]
    queryset = User.objects.all()
    serializer_class = UserDetailSerializer
    lookup_field = 'id'

class AddressListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CustomerAddressSerializer

    def get_queryset(self):
        return CustomerAddress.objects.filter(user=self.request.user).order_by('-is_default', '-created_at')

class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CustomerAddressSerializer

    def get_queryset(self):
        return CustomerAddress.objects.filter(user=self.request.user)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        current_password = serializer.validated_data['current_password']
        new_password = serializer.validated_data['new_password']

        user = request.user
        if not user.check_password(current_password):
            return Response(
                {
                    "error": {
                        "code": "INVALID_PASSWORD",
                        "message": "Current password is incorrect.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.set_password(new_password)
        user.save(update_fields=['password'])
        return Response({"message": "Password updated successfully."}, status=status.HTTP_200_OK)


class PasswordResetRequestView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email'].strip()

        generic_response = {
            "message": "If an account exists for that email, a reset link has been sent."
        }

        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if not user:
            return Response(generic_response, status=status.HTTP_200_OK)

        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        expires_at = timezone.now() + datetime.timedelta(minutes=15)

        reset_record = PasswordResetToken.objects.create(
            user=user,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        reset_url = f"{settings.FRONTEND_SITE_URL}/reset-password?token={raw_token}"
        try:
            requests.post(
                f"{settings.NOTIFICATION_SERVICE_URL}/internal/notifications/",
                json={
                    "user_id": user.id,
                    "channel": "EMAIL",
                    "event_type": "PASSWORD_RESET",
                    "idempotency_key": f"pw-reset:{reset_record.id}",
                    "recipient": user.email,
                    "subject": "Reset your Clothes EC password",
                    "message": (
                        f"Use this link within 15 minutes to reset your password: {reset_url}"
                    ),
                    "metadata": {"reset_url": reset_url},
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=3.0,
            )
        except Exception as exc:
            logger.warning("Non-blocking failure sending password reset notification: %s", exc)

        return Response(generic_response, status=status.HTTP_200_OK)


class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_token = serializer.validated_data['token'].strip()
        new_password = serializer.validated_data['new_password']

        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        now = timezone.now()

        with transaction.atomic():
            reset_token = (
                PasswordResetToken.objects.select_for_update()
                .select_related('user')
                .filter(
                    token_hash=token_hash,
                    used_at__isnull=True,
                    expires_at__gt=now,
                )
                .first()
            )
            if not reset_token or not reset_token.user.is_active:
                return Response(
                    {
                        "error": {
                            "code": "INVALID_OR_EXPIRED_TOKEN",
                            "message": "This password reset token is invalid or has expired.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            reset_token.user.set_password(new_password)
            reset_token.user.save(update_fields=['password'])
            reset_token.used_at = now
            reset_token.save(update_fields=['used_at'])

        return Response(
            {"message": "Password has been reset successfully."},
            status=status.HTTP_200_OK,
        )
