# 💳 Payment Service

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Port](https://img.shields.io/badge/Port-8004-blue?style=for-the-badge)](#)
[![Database](https://img.shields.io/badge/Database-payment__db-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](#)

<p align="center">
  <strong>National Bank of Cambodia (NBC) Bakong KHQR EMVCo payments and verification engine.</strong>
</p>

</div>

---

## 📖 Overview

The **Payment Service** generates EMVCo-compliant Dynamic Bakong KHQR codes, communicates with the NBC Bakong Open API for MD5 hash transaction verification, logs payment audits, and coordinates order settlement with `order-service`.

---

## 🔐 Key Security & Architectural Features

- **Fail-Closed Verification Guard (`ALLOW_DEMO_PAYMENT_VERIFICATION`)**:
  - In production, simulated verification without genuine Bakong gateway communication is strictly disabled by default (`ALLOW_DEMO_PAYMENT_VERIFICATION=False`).
  - Rejects mock verifications with explicit HTTP 400 errors unless explicitly configured for local development.
- **Order State Guard on Payment Initiation**:
  - Before issuing a KHQR payload or initiating payment, validates the order status with `order-service`.
  - Rejects payments for orders marked as `CANCELLED`, `DELIVERED`, or `REFUNDED` (HTTP 400 `INVALID_ORDER_STATUS`).
- **Timing & Existence Disclosure Protection**:
  - In `PaymentOrderByUUIDView`, caller credentials (`X-Order-Token` or user session) are validated *before* querying the payment database, eliminating resource timing side-channels and record enumeration.
- **Atomic Order Synchronization & Rollback**:
  - Payment status updates and downstream order state synchronizations execute inside safe transactional blocks. If order state updates fail, the payment transition rolls back.

---

## 📡 API Endpoints

### Payment Lifecycle (`/api/v1/payments/`)

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/payments/create/` | Public / Auth | Generate dynamic Bakong KHQR EMVCo string and QR image |
| `POST` | `/api/v1/payments/verify/` | Public / Auth | Verify payment status via Bakong MD5 hash API |
| `GET` | `/api/v1/payments/order/<order_id>/` | Owner / `X-Order-Token` | Retrieve payment record and settlement status by Order UUID |

### Internal & Health Endpoints

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/internal/payments/callback/` | Internal (`X-Internal-Service-Key`) | Webhook callback from payment gateway |
| `GET` | `/health/` | Public | Liveness and readiness probe |

---

## ⚙️ Environment Variables

```env
PORT=8004
DEBUG=False
SECRET_KEY=your-django-secret-key
DATABASE_URL=postgres://ec_user:ec_password@postgres:5432/payment_db
INTERNAL_SERVICE_KEY=ec-internal-shared-secret-key-2026
ORDER_SERVICE_URL=http://order-service:8000
BAKONG_API_URL=https://api-bakong.nbc.gov.kh/v1
BAKONG_MERCHANT_ID=your-bakong-merchant-id
BAKONG_MERCHANT_NAME=Clothes Brand
ALLOW_DEMO_PAYMENT_VERIFICATION=False
```

---

## 🧪 Testing

```bash
# Run service test suite
pytest -v -p no:cacheprovider
```
