# 🐍 @ec/py-common

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![DRF](https://img.shields.io/badge/DRF-3.15-red?style=for-the-badge)](https://www.django-rest-framework.org/)

<p align="center">
  <strong>Shared Python utilities and security helpers for Clothes™ microservices</strong><br />
  Centralized JWT authentication, NBC Bakong KHQR EMVCo generation, inter-service HMAC permissions, and DRF response standardization.
</p>

</div>

---

## 📖 Overview

`py-common` is an internal Python package installed across all Django microservices (`user-service`, `product-service`, `order-service`, `payment-service`, `notification-service`). It prevents code duplication by providing verified, secure shared modules for cryptographic operations, API standardization, and microservice communication.

---

## 📂 Modules & Capabilities

### 1. `py_common.auth`
JWT token issuance and decoding helpers:
- `generate_jwt_tokens(user_id, email, username, secret_key, expiration_hours=24)`: Creates paired access and refresh HS256 tokens.
- `decode_jwt_token(token, secret_key, expected_type='access')`: Verifies signature, expiration, and enforces `token_type` matching.

### 2. `py_common.khqr`
National Bank of Cambodia (NBC) Bakong KHQR compliant EMVCo generator:
- `generate_khqr_string(...)`: Generates standardized EMVCo QR payloads with merchant account, transaction amount, currency code (USD `840` / KHR `116`), and CRC-16-CCITT checksums.
- `calculate_crc16(payload)`: ISO/IEC 13239 CRC-16 computation.
- `map_bank_code(code)`: Translates Bakong bank participant IDs.

### 3. `py_common.permissions`
Inter-service microservice security:
- `IsInternalService`: DRF permission class that guards `/internal/*` endpoints. Compares `X-Internal-Service-Key` header against `INTERNAL_SERVICE_KEY` using constant-time evaluation to block unauthorized cluster callers.

### 4. `py_common.responses`
Uniform JSON response formatting for Django REST Framework:
- `api_success(data=None, message="Success", status_code=200)`: Standard `{ "success": true, "message": "...", "data": ... }`.
- `api_error(message="...", error=None, status_code=400)`: Standard `{ "success": false, "message": "...", "error": ... }`.

---

## 🛠️ Installation & Development

When working in local virtual environments:

```bash
# Editable install in a microservice virtualenv
pip install -e packages/py-common
```
