# 📦 Order Service

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Port](https://img.shields.io/badge/Port-8003-blue?style=for-the-badge)](#)
[![Database](https://img.shields.io/badge/Database-order__db-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](#)

<p align="center">
  <strong>Cart management, checkout orchestration, authoritative server pricing, and delivery dispatch tracking.</strong>
</p>

</div>

---

## 📖 Overview

The **Order Service** coordinates the shopping cart, checkout orchestration, order state transitions, stock confirmation, delivery shipments, and courier dispatch telemetry.

---

## 🔐 Key Security & Architectural Features

- **Authoritative Server Pricing**:
  - Rejects client-supplied prices or totals. Item prices are authoritatively verified against `product-service` reservations.
- **Order State Machine Integrity**:
  - Enforces strict unidirectional state flows (`PENDING` -> `CONFIRMED` -> `PAID` -> `SHIPPED` -> `DELIVERED`).
  - Webhooks and payment callbacks cannot resurrect `CANCELLED` orders (`ORDER_ALREADY_CANCELLED`).
  - Transition to `PAID` requires `ProductServiceClient.confirm_stock()` to succeed; on failure, the order is transitioned to `FAILED`.
- **Rider Token & Delivery Isolation**:
  - Customer endpoint (`/orders/<order_number>/delivery/`) returns `PublicDeliveryShipmentSerializer`, omitting sensitive rider GPS telemetry tokens.
  - Admin/Internal endpoints return `AdminDeliveryShipmentSerializer`, allowing dispatchers to issue authenticated GPS sharing links.
  - Constant-time `hmac.compare_digest` with non-empty token validation prevents unauthorized access.
- **Bypass Protection**:
  - `X-Skip-Stock-Reservation` header is stripped by the Nginx API gateway and only honored in development (`DEBUG=True`) when presenting valid internal HMAC secrets.

---

## 📡 API Endpoints

### Cart & Orders (`/api/v1/cart/`, `/api/v1/orders/`)

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/cart/` | Session / User | Retrieve current shopping cart contents |
| `POST` | `/api/v1/cart/items/` | Session / User | Add or update variant items in cart |
| `DELETE` | `/api/v1/cart/items/<id>/` | Session / User | Remove item from cart |
| `GET` | `/api/v1/orders/` | Authenticated | List orders placed by current user |
| `POST` | `/api/v1/orders/` | Public / Auth | Create new order (validates reservations and calculates totals) |
| `GET` | `/api/v1/orders/<order_number>/` | Owner / Token | Retrieve order details and items |
| `GET` | `/api/v1/orders/<order_number>/delivery/` | Owner / `X-Order-Token` | Customer view of delivery status and route (no rider token) |

### Fleet Delivery & Telemetry

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/orders/delivery/rider/<tracking_number>/` | `X-Rider-Token` | Rider mobile telemetry and delivery destination coordinates |
| `POST` | `/api/v1/orders/delivery/rider/<tracking_number>/` | `X-Rider-Token` | Update courier live GPS coordinates and location pin |

### Internal & Administrative Endpoints

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/internal/orders/<order_number>/summary/` | Internal (`X-Internal-Service-Key`) | Authoritative order summary (amount, currency, status) |
| `PATCH`| `/internal/orders/<order_number>/status/` | Internal (`X-Internal-Service-Key`) | Update order status and trigger stock confirmation |
| `PATCH`| `/api/v1/orders/admin/<order_number>/status/`| Admin Staff | Admin dashboard order status transition |
| `GET` | `/health/` | Public | Liveness and readiness probe |

---

## ⚙️ Environment Variables

```env
PORT=8003
DEBUG=False
SECRET_KEY=your-django-secret-key
DATABASE_URL=postgres://ec_user:ec_password@postgres:5432/order_db
INTERNAL_SERVICE_KEY=ec-internal-shared-secret-key-2026
PRODUCT_SERVICE_URL=http://product-service:8000
PAYMENT_SERVICE_URL=http://payment-service:8000
NOTIFICATION_SERVICE_URL=http://notification-service:8000
```

---

## 🧪 Testing

```bash
# Run service test suite
pytest -v -p no:cacheprovider
```
