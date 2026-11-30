# 👤 User Service

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Port](https://img.shields.io/badge/Port-8001-blue?style=for-the-badge)](#)
[![Database](https://img.shields.io/badge/Database-user__db-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](#)

<p align="center">
  <strong>User identity, authentication, profile management, and customer address registry.</strong>
</p>

</div>

---

## 📖 Overview

The **User Service** manages customer accounts, credentials, JWT authentication, Google OAuth verification, user profiles, and address book entries for checkout delivery.

---

## 🔐 Key Security & Architectural Features

- **Google OAuth Verification**: Supports both authorization code flow and Google ID token validation, strictly enforcing a verified Google email (`email_verified=True`) and active account state.
- **Fail-Closed Token Refresh**: Token refresh operations (`/api/v1/auth/token/refresh/`) verify that the user's `is_active` flag is true, preventing deactivated or banned accounts from extending sessions.
- **IDOR Protection (`IsSelfOrAdmin`)**: Users can only read and mutate their own profile and address book. Administrative privilege escalation (`is_staff`, `is_superuser`, `is_active`) is protected via read-only serializer fields.
- **Health Check Error Sanitization**: `/health/` returns `{"status": "ok"}` or `{"status": "error"}` without exposing internal database connection strings, passwords, or stack traces.

---

## 📡 API Endpoints

### Authentication & Profile (`/api/v1/auth/`, `/api/v1/users/`)

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register/` | Public | Register new customer account |
| `POST` | `/api/v1/auth/login/` | Public | Authenticate with email/password and obtain JWT pair |
| `POST` | `/api/v1/auth/token/refresh/` | Public | Exchange valid refresh token for new access token |
| `POST` | `/api/v1/auth/google/` | Public | Exchange Google auth code or ID token for JWT session |
| `GET` | `/api/v1/users/me/` | Authenticated | Retrieve current user profile |
| `PATCH` | `/api/v1/users/me/` | Authenticated | Update user profile details |

### Customer Address Book (`/api/v1/addresses/`)

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/addresses/` | Authenticated | List all saved addresses for current user |
| `POST` | `/api/v1/addresses/` | Authenticated | Create a new delivery address |
| `GET` | `/api/v1/addresses/<id>/` | Authenticated (Owner) | Retrieve specific address |
| `PUT/PATCH`| `/api/v1/addresses/<id>/` | Authenticated (Owner) | Update address details |
| `DELETE` | `/api/v1/addresses/<id>/` | Authenticated (Owner) | Remove saved address |

### Internal & Health Endpoints

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/internal/users/<id>/` | Internal (`X-Internal-Service-Key`) | Inter-service user verification lookup |
| `GET` | `/health/` | Public | Liveness and readiness health probe |

---

## ⚙️ Environment Variables

```env
PORT=8001
DEBUG=False
SECRET_KEY=your-django-secret-key
DATABASE_URL=postgres://ec_user:ec_password@postgres:5432/user_db
INTERNAL_SERVICE_KEY=ec-internal-shared-secret-key-2026
GOOGLE_CLIENT_ID=your-google-oauth-client-id
GOOGLE_CLIENT_SECRET=your-google-oauth-client-secret
```

---

## 🧪 Testing

```bash
# Run service test suite
pytest -v -p no:cacheprovider
```
