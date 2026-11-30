# 🏷️ Product Service

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Port](https://img.shields.io/badge/Port-8002-blue?style=for-the-badge)](#)
[![Database](https://img.shields.io/badge/Database-product__db-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](#)

<p align="center">
  <strong>Product catalog, variant attributes, and row-locked inventory reservations.</strong>
</p>

</div>

---

## 📖 Overview

The **Product Service** serves as the authoritative source for product merchandise, department classifications, size/color variant combinations, stock availability, and high-concurrency stock reservations.

---

## 🔐 Key Security & Architectural Features

- **Row-Locked Stock Reservations (`ReservationService`)**:
  - Uses `select_for_update()` inside database transactions to lock inventory rows when placing temporary holds during checkout.
  - Guarantees zero overselling even during extreme concurrent purchase traffic.
- **Authoritative Server Pricing**:
  - The reservation payload stores authoritative unit prices directly from the product database. Downstream services (`order-service`) use these prices to prevent client-side price tampering.
- **Reservation Expiry Management**:
  - Reservations have an active TTL (default 15 minutes).
  - Cleaned up automatically via the `/internal/inventory/reap-expired/` endpoint and scheduled Kubernetes CronJob.
- **Sanitized Health Checks**:
  - Database connectivity probes avoid echoing raw credentials or hostnames upon failure.

---

## 📡 API Endpoints

### Public Catalog (`/api/v1/catalog/`, `/api/v1/inventory/`)

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/catalog/products/` | Public | List products with pagination, category, and department filtering |
| `GET` | `/api/v1/catalog/products/<id_or_slug>/` | Public | Retrieve product details with variant options and imagery |
| `GET` | `/api/v1/catalog/categories/` | Public | List all product departments and subcategories |
| `GET` | `/api/v1/inventory/stock/<sku>/` | Public | Check real-time stock availability for a specific variant SKU |

### Internal Inventory & Reservation Endpoints (`/internal/inventory/`)

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/internal/inventory/reserve/` | Internal (`X-Internal-Service-Key`) | Create temporary row-locked reservation for checkout |
| `POST` | `/internal/inventory/confirm/` | Internal (`X-Internal-Service-Key`) | Deduct reserved stock upon verified payment |
| `POST` | `/internal/inventory/release/` | Internal (`X-Internal-Service-Key`) | Release stock back to available pool on cancellation |
| `POST` | `/internal/inventory/reap-expired/`| Internal (`X-Internal-Service-Key`) | Sweep and release reservations past TTL |
| `GET` | `/health/` | Public | Health and readiness check |

---

## ⚙️ Environment Variables

```env
PORT=8002
DEBUG=False
SECRET_KEY=your-django-secret-key
DATABASE_URL=postgres://ec_user:ec_password@postgres:5432/product_db
INTERNAL_SERVICE_KEY=ec-internal-shared-secret-key-2026
RESERVATION_TTL_MINUTES=15
```

---

## 🧪 Testing

```bash
# Run service test suite
pytest -v -p no:cacheprovider
```
