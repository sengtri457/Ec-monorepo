# 🔔 Notification Service

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Port](https://img.shields.io/badge/Port-8005-blue?style=for-the-badge)](#)
[![Database](https://img.shields.io/badge/Database-notification__db-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](#)

<p align="center">
  <strong>Multi-channel notification engine supporting Telegram Bot and transactional SMTP email.</strong>
</p>

</div>

---

## 📖 Overview

The **Notification Service** handles event-driven notifications triggered by user actions, order status changes, and payment completions across Telegram messenger and transactional email channels.

---

## 🔐 Key Security & Architectural Features

- **Caller-Scoped Queryset Protection**:
  - Non-administrative callers can only retrieve notifications where `user_id` strictly matches the verified JWT `user_id`.
  - When tokens lack a valid `user_id` (e.g., guest checkouts), `_scoped_notification_queryset` returns `Notification.objects.none()`, preventing guest records from leaking to anonymous callers.
- **Multi-Channel Dispatch Hooks**:
  - **Telegram Bot Dispatch**: Formats Markdown order receipt summaries and dispatches directly to customer Telegram chats.
  - **SMTP Email Dispatch**: Sends transactional HTML receipts and status alerts.
- **Failure Auditing**:
  - Records delivery failures with status `FAILED` and persists error message diagnostics without dropping events silently.
- **Inter-Service Protection**:
  - Outbound notification requests from `order-service` or `payment-service` must supply a valid `X-Internal-Service-Key` to `/internal/notifications/send/`.

---

## 📡 API Endpoints

### User Notifications (`/api/v1/notifications/`)

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/notifications/` | Authenticated | List notifications scoped to the calling user |
| `POST` | `/api/v1/notifications/<id>/read/` | Authenticated (Owner) | Mark a notification as read |

### Internal & Health Endpoints

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/internal/notifications/send/` | Internal (`X-Internal-Service-Key`) | Trigger multi-channel notification dispatch |
| `GET` | `/health/` | Public | Liveness and readiness probe |

---

## ⚙️ Environment Variables

```env
PORT=8005
DEBUG=False
SECRET_KEY=your-django-secret-key
DATABASE_URL=postgres://ec_user:ec_password@postgres:5432/notification_db
INTERNAL_SERVICE_KEY=ec-internal-shared-secret-key-2026
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=notifications@yourdomain.com
EMAIL_HOST_PASSWORD=your-app-password
EMAIL_USE_TLS=True
```

---

## 🧪 Testing

```bash
# Run service test suite
pytest -v -p no:cacheprovider
```
