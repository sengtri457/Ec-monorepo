from unittest.mock import Mock, patch
import pytest
from rest_framework import status
from rest_framework.test import APIClient
from apps.accounts.models import User
from apps.accounts.authentication import generate_tokens_for_user

@pytest.fixture
def api_client():
    return APIClient()

@pytest.fixture
def create_user():
    def _create_user(email="testuser@example.com", username="testuser", password="password123"):
        return User.objects.create_user(
            email=email,
            username=username,
            password=password,
            phone="+85512345678",
            telegram="@testuser"
        )
    return _create_user

@pytest.fixture
def auth_client(api_client, create_user):
    user = create_user()
    tokens = generate_tokens_for_user(user)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return api_client, user

@pytest.mark.django_db
class TestUserService:

    def test_health_check(self, api_client):
        response = api_client.get('/health/')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['service'] == 'user-service'
        assert data['status'] == 'healthy'
        assert data['database'] == 'healthy'

    def test_user_registration_success(self, api_client):
        payload = {
            "email": "newuser@example.com",
            "username": "newuser",
            "password": "strongpassword123",
            "phone": "+85598765432",
            "telegram": "@newuser",
            "first_name": "Sokha",
            "last_name": "Chan"
        }
        response = api_client.post('/api/v1/auth/register/', payload, format='json')
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "tokens" in data
        assert "access" in data["tokens"]
        assert "refresh" in data["tokens"]
        assert data["user"]["email"] == "newuser@example.com"
        assert data["user"]["first_name"] == "Sokha"
        assert data["user"]["last_name"] == "Chan"
        user = User.objects.get(email="newuser@example.com")
        assert user.first_name == "Sokha"
        assert user.last_name == "Chan"

    def test_user_registration_duplicate_email_fails(self, api_client, create_user):
        create_user(email="duplicate@example.com", username="user1")
        payload = {
            "email": "duplicate@example.com",
            "username": "user2",
            "password": "strongpassword123"
        }
        response = api_client.post('/api/v1/auth/register/', payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_user_login_success(self, api_client, create_user):
        create_user(email="login@example.com", username="loginuser", password="securepassword")
        payload = {
            "email": "login@example.com",
            "password": "securepassword"
        }
        response = api_client.post('/api/v1/auth/login/', payload, format='json')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "tokens" in data
        assert "access" in data["tokens"]
        assert data["user"]["email"] == "login@example.com"

    def test_user_login_invalid_password_fails(self, api_client, create_user):
        create_user(email="login@example.com", username="loginuser", password="securepassword")
        payload = {
            "email": "login@example.com",
            "password": "wrongpassword"
        }
        response = api_client.post('/api/v1/auth/login/', payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_token_refresh(self, api_client, create_user):
        user = create_user()
        tokens = generate_tokens_for_user(user)
        response = api_client.post('/api/v1/auth/refresh/', {'refresh': tokens['refresh']}, format='json')
        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.json()

    def test_get_current_user_profile(self, auth_client):
        client, user = auth_client
        response = client.get('/api/v1/users/me/')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['id'] == user.id
        assert data['email'] == user.email

    def test_unauthenticated_request_rejected(self, api_client):
        response = api_client.get('/api/v1/users/me/')
        assert response.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)

    def test_customer_address_creation_and_listing(self, auth_client):
        client, _ = auth_client
        address_payload = {
            "full_name": "Sokha Mean",
            "phone": "+85512999888",
            "city_province": "Phnom Penh",
            "khan_district": "Daun Penh",
            "sangkat_commune": "Phsar Thmey 1",
            "street_address": "Street 128, House #14",
            "landmark": "Near Central Market",
            "is_default": True
        }
        response = client.post('/api/v1/addresses/', address_payload, format='json')
        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()['full_name'] == "Sokha Mean"
        assert response.json()['is_default'] is True

        # Create a second address as default, verifying that the first address's default flag is cleared
        second_address = {
            "full_name": "Sokha Office",
            "phone": "+85512999888",
            "city_province": "Phnom Penh",
            "khan_district": "Chamkarmon",
            "street_address": "Norodom Blvd",
            "is_default": True
        }
        response2 = client.post('/api/v1/addresses/', second_address, format='json')
        assert response2.status_code == status.HTTP_201_CREATED

        # Verify address list
        list_response = client.get('/api/v1/addresses/')
        assert list_response.status_code == status.HTTP_200_OK
        results = list_response.json()['results'] if 'results' in list_response.json() else list_response.json()
        assert len(results) == 2
        # Verify only one is default
        defaults = [addr for addr in results if addr['is_default']]
        assert len(defaults) == 1
        assert defaults[0]['full_name'] == "Sokha Office"

    def test_google_auth_rejects_raw_email_without_token(self, api_client, create_user):
        create_user(email="victim@example.com", username="victim")
        response = api_client.post(
            '/api/v1/auth/google/',
            {"email": "victim@example.com", "name": "Attacker"},
            format='json',
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_google_auth_rejects_mismatched_aud_id_token(self, api_client, monkeypatch):
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "expected-client-id.apps.googleusercontent.com")
        mock_resp = Mock(ok=True, status_code=200)
        mock_resp.json.return_value = {
            "email": "victim@example.com",
            "name": "Victim",
            "aud": "evil-client-id.apps.googleusercontent.com",
            "email_verified": "true",
        }
        with patch("apps.accounts.views.requests.get", return_value=mock_resp):
            response = api_client.post(
                '/api/v1/auth/google/',
                {"id_token": "fake-google-id-token"},
                format='json',
            )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_user_cannot_self_escalate_is_staff_via_me_patch(self, auth_client):
        client, user = auth_client
        response = client.patch(
            '/api/v1/users/me/',
            {"first_name": "Updated", "is_staff": True, "is_active": False},
            format='json',
        )
        assert response.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.first_name == "Updated"
        assert user.is_staff is False
        assert user.is_active is True

    def test_user_detail_blocks_other_customer_idor(self, auth_client, create_user):
        client, owner = auth_client
        other_user = create_user(email="other@example.com", username="otheruser")

        other_res = client.get(f'/api/v1/users/{other_user.id}/')
        assert other_res.status_code == status.HTTP_403_FORBIDDEN

        self_res = client.get(f'/api/v1/users/{owner.id}/')
        assert self_res.status_code == status.HTTP_200_OK

        staff_user = User.objects.create_user(
            email="staff@example.com",
            username="staffuser",
            password="password123",
            is_staff=True,
        )
        staff_tokens = generate_tokens_for_user(staff_user)
        staff_client = APIClient()
        staff_client.credentials(HTTP_AUTHORIZATION=f"Bearer {staff_tokens['access']}")
        staff_res = staff_client.get(f'/api/v1/users/{other_user.id}/')
        assert staff_res.status_code == status.HTTP_200_OK

    def test_google_auth_code_flow_requires_truthy_email_verified(self, api_client, monkeypatch):
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "expected-client-id.apps.googleusercontent.com")
        monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "expected-secret")
        token_resp = Mock(ok=True, status_code=200)
        token_resp.json.return_value = {"access_token": "google-access-tok"}
        userinfo_resp = Mock(ok=True, status_code=200)
        userinfo_resp.json.return_value = {"email": "unverified@example.com", "name": "No Flag"}
        with (
            patch("apps.accounts.views.requests.post", return_value=token_resp),
            patch("apps.accounts.views.requests.get", return_value=userinfo_resp),
        ):
            response = api_client.post(
                '/api/v1/auth/google/',
                {"code": "auth-code-123"},
                format='json',
            )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_google_auth_rejects_inactive_user(self, api_client, monkeypatch, create_user):
        user = create_user(email="banned@example.com", username="banneduser")
        user.is_active = False
        user.save(update_fields=['is_active'])
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "expected-client-id.apps.googleusercontent.com")
        mock_resp = Mock(ok=True, status_code=200)
        mock_resp.json.return_value = {
            "email": "banned@example.com",
            "name": "Banned User",
            "aud": "expected-client-id.apps.googleusercontent.com",
            "email_verified": "true",
        }
        with patch("apps.accounts.views.requests.get", return_value=mock_resp):
            response = api_client.post(
                '/api/v1/auth/google/',
                {"id_token": "valid-token-for-banned-user"},
                format='json',
            )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_refresh_token_rejects_inactive_user(self, api_client, create_user):
        user = create_user(email="disabled@example.com", username="disableduser")
        tokens = generate_tokens_for_user(user)
        user.is_active = False
        user.save(update_fields=['is_active'])

        response = api_client.post(
            '/api/v1/auth/refresh/',
            {"refresh": tokens['refresh']},
            format='json',
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_change_password_requires_correct_current_password_and_updates_hash(self, auth_client):
        client, user = auth_client

        bad = client.post(
            '/api/v1/auth/password/change/',
            {"current_password": "wrongpassword", "new_password": "newpassword123"},
            format='json',
        )
        assert bad.status_code == status.HTTP_400_BAD_REQUEST

        short = client.post(
            '/api/v1/auth/password/change/',
            {"current_password": "password123", "new_password": "short"},
            format='json',
        )
        assert short.status_code == status.HTTP_400_BAD_REQUEST

        ok = client.post(
            '/api/v1/auth/password/change/',
            {"current_password": "password123", "new_password": "newpassword123"},
            format='json',
        )
        assert ok.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.check_password("newpassword123")

    def test_password_reset_request_returns_generic_200_for_unknown_email(self, api_client, create_user):
        unknown_res = api_client.post(
            '/api/v1/auth/password/reset-request/',
            {"email": "nonexistent@example.com"},
            format='json',
        )
        assert unknown_res.status_code == status.HTTP_200_OK
        assert "If an account exists" in unknown_res.json()["message"]

        user = create_user(email="resetuser@example.com", username="resetuser")
        with patch("apps.accounts.views.requests.post") as mock_post:
            known_res = api_client.post(
                '/api/v1/auth/password/reset-request/',
                {"email": user.email},
                format='json',
            )
        assert known_res.status_code == status.HTTP_200_OK
        assert known_res.json() == unknown_res.json()
        assert mock_post.called

    def test_password_reset_confirm_consumes_token_once_and_rejects_reuse(self, api_client, create_user):
        user = create_user(email="confirmuser@example.com", username="confirmuser")
        captured = {}

        def fake_post(url, json=None, headers=None, timeout=None):
            captured["payload"] = json
            return Mock(ok=True, status_code=200)

        with patch("apps.accounts.views.requests.post", side_effect=fake_post):
            req_res = api_client.post(
                '/api/v1/auth/password/reset-request/',
                {"email": user.email},
                format='json',
            )
        assert req_res.status_code == status.HTTP_200_OK
        reset_url = captured["payload"]["metadata"]["reset_url"]
        raw_token = reset_url.split("token=")[-1]

        ok_res = api_client.post(
            '/api/v1/auth/password/reset-confirm/',
            {"token": raw_token, "new_password": "BrandNewPassword123!"},
            format='json',
        )
        assert ok_res.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.check_password("BrandNewPassword123!")

        reuse_res = api_client.post(
            '/api/v1/auth/password/reset-confirm/',
            {"token": raw_token, "new_password": "AnotherPassword123!"},
            format='json',
        )
        assert reuse_res.status_code == status.HTTP_400_BAD_REQUEST

    def test_seed_users_is_idempotent_across_repeated_calls(self, db):
        from django.core.management import call_command

        call_command("seed_users")
        call_command("seed_users")
        assert User.objects.filter(email="admin@clothes.ec", is_staff=True).exists()

