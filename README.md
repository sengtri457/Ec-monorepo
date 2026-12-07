# 🛍️ Clothes™ — Enterprise E-Commerce Monorepo

<div align="center">

[![Next.js](https://img.shields.io/badge/Next.js-16.4.2-black?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19.3.0-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![Django](https://img.shields.io/badge/Django-6.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-Enabled-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Kustomize-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white)](https://kubernetes.io/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![Turborepo](https://img.shields.io/badge/Turborepo-Monorepo-EF4444?style=for-the-badge&logo=turborepo&logoColor=white)](https://turbo.build/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

<p align="center">
  <strong>"Accessible Conscious Luxury"</strong><br />
  A distributed, cloud-native microservices e-commerce platform featuring high-performance Next.js 16 frontends, an Nginx API Gateway, 5 decoupled Django microservices, Bakong KHQR EMVCo payments, MapLibre GL vector tracking, and production-grade DevSecOps pipelines.
</p>

[Architecture](#-system-architecture) • [Directory Layout](#-repository-structure) • [Quick Start](#-quick-start) • [Microservices](#-backend-microservices) • [Testing & CI/CD](#-testing--quality-assurance) • [Security](#-security--guardrails) • [Documentation](#-documentation-index)

</div>

---

## 📖 Overview

**Clothes™** is a modern e-commerce monorepo engineered to provide an uncompromised standard of accessible conscious luxury. Designed with high-availability, scalability, and resilience in mind, this repository showcases the full evolution from a legacy Django monolith into a distributed, multi-tenant microservices architecture orchestrated with **Turborepo**, **Docker Compose**, and **Kubernetes (Kustomize)**.

### Key Capabilities
- 🌟 **Consumer Storefront (`apps/web`)**: Next.js 16 App Router application with hybrid rendering (SSG, SSR, CSR), kinetic garment showcase rack, real-time cart, localized Cambodia checkout, and client-side invoice generation.
- 🚚 **Admin & Fleet Dispatch Portal (`apps/admin`)**: Operations management dashboard with real-time MapLibre vector dispatch tracking, order lifecycle transitions, courier token GPS links, and inventory administration.
- 🛡️ **Hardened API Gateway (`backend/api-gateway`)**: Nginx reverse proxy routing `/api/v1/*` traffic to downstream services while strictly blocking internal administrative routes (`/internal/*`).
- **Domain-Driven Microservices (`backend/services/`)**: Decoupled Django 6.1 microservices for Users, Products & Reservations, Orders & Fulfillment, Bakong KHQR Payments, and Event Notifications.
- 🗺️ **Shared Vector Basemap (`packages/map-basemap`)**: Pure MapLibre GL vector tile layer package optimized for Cambodia road networks, courier dispatch, and live location delivery tracking without external proprietary API keys.
- 🔒 **DevSecOps & Fail-Closed Guardrails**: Automated secret scanning (Gitleaks), container vulnerability auditing (`pip-audit`), timing-safe HMAC authorization, row-level locking for inventory reservations, and zero unhandled migration drift.

---

## 🏛️ System Architecture

```
                                ┌────────────────────────┐
                                │   Client Browser /     │
                                │   Mobile Web App       │
                                └───────────┬────────────┘
                                            │ HTTP / JSON
                                            ▼
                                ┌────────────────────────┐
                                │   Nginx API Gateway    │  (Compose :80 / K8s :30080)
                                │  (Reverse Proxy / TLS) │
                                └─────┬──────┬─────┬─────┘
                                      │      │     │
         ┌────────────────────────────┼──────┼─────┴────────────────────────────┐
         │ /api/v1/auth, /users       │      │ /api/v1/orders, /cart           │ /api/v1/payments
         ▼                            ▼      ▼                                 ▼
┌───────────────────┐    ┌─────────────────────┐    ┌────────────────────┐    ┌────────────────────┐
│   User Service    │    │   Product Service   │    │   Order Service    │    │  Payment Service   │
│   (Port 8001)     │    │     (Port 8002)     │    │    (Port 8003)     │    │    (Port 8004)     │
└─────────┬─────────┘    └──────────┬──────────┘    └─────────┬──────────┘    └─────────┬──────────┘
          │                         │                         │                         │
          │                         │ (Row-locked stock)      │ (Verify & deduct)       │ (KHQR EMVCo)
          │                         └─────────◄───────────────┘                         │
          │                                                   │ (Order status sync)     │
          │                                                   └─────────────────────────┘
          ▼                                                                             ▼
┌───────────────────┐                                                         ┌────────────────────┐
│ Multi-Tenant DB   │ ◄── [user_db, product_db, order_db, payment_db,         │ Notification Svc   │
│ (PostgreSQL 16)   │      notification_db]                                   │    (Port 8005)     │
└───────────────────┘                                                         └─────────┬──────────┘
                                                                                        │
                                                                   [Telegram Bot / SMTP Dispatch]
```

---

## 📂 Repository Structure

```text
.
├── apps/
│   ├── admin/                         # Operations & Fleet Dispatch Portal (Next.js 16, React 19)
│   └── web/                           # Consumer Storefront & Lookbook (Next.js 16, Tailwind v4)
├── backend/
│   ├── api-gateway/                   # Nginx reverse proxy configuration & route mappings
│   ├── ecommerce-django-backend/      # Reference legacy monolith (for audit & migration tests)
│   └── services/                      # Distributed Django 6.1 microservices
│       ├── notification-service/      # Telegram & Email dispatch service (Port 8005)
│       ├── order-service/             # Order orchestration, cart & delivery tracking (Port 8003)
│       ├── payment-service/           # Bakong KHQR EMVCo generation & verification (Port 8004)
│       ├── product-service/           # Catalog, inventory & row-locked reservations (Port 8002)
│       └── user-service/              # Authentication, Google OAuth & customer profiles (Port 8001)
├── packages/
│   ├── map-basemap/                   # Reusable MapLibre GL vector map package
│   ├── py-common/                     # Shared Python utilities (JWT, KHQR, HMAC, API responses)
│   ├── types/                         # Shared TypeScript interfaces & API contracts
│   └── typescript-config/             # Shared tsconfigs (base, nextjs, react-library)
├── infrastructure/
│   ├── docker/                        # Dual-profile Docker Compose environment (core & full)
│   ├── kubernetes/                    # Kustomize manifests (base & local development overlays)
│   └── postgres/                      # Multi-tenant PostgreSQL initialization scripts
├── scripts/                           # Cross-platform test runners, build & deploy scripts
└── docs/                              # Architecture blueprints, migration guides & changelog
```

---

## 🚀 Quick Start

### Prerequisites
- [Node.js](https://nodejs.org/) `>= 20.0.0`
- [pnpm](https://pnpm.io/) `>= 10.0.0`
- [Python](https://www.python.org/) `>= 3.12.0`
- [Docker & Docker Compose](https://www.docker.com/) `>= 24.0.0`
- Optional: [kubectl](https://kubernetes.io/docs/tasks/tools/) & [Minikube](https://minikube.sigs.k8s.io/) for Kubernetes deployments

### Option 1: Full Docker Compose Environment (Recommended)

Boot the entire microservices stack, database, gateway, and frontends with a single command:

```bash
# Clone the repository
git clone https://github.com/sengtri457/Ec-monorepo.git
cd Ec-monorepo

# Start all microservices, API Gateway, and PostgreSQL
docker compose -f infrastructure/docker/docker-compose.yml --profile all up --build -d

# Check running container health
docker compose -f infrastructure/docker/docker-compose.yml ps
```

Access points:
- **Web Storefront:** [http://localhost:3000](http://localhost:3000)
- **Admin Dispatch Portal:** [http://localhost:3001](http://localhost:3001)
- **API Gateway Entrypoint:** [http://localhost:80/api/v1/](http://localhost:80/api/v1/)

One-command demo seed & smoke check:

```bash
./scripts/bootstrap-demo.sh --target compose   # or .\scripts\bootstrap-demo.ps1 -Target compose on Windows
```

### Option 2: Local Development with Turborepo

Run frontend applications locally while connecting to containerized or local backends:

```bash
# 1. Install monorepo dependencies
pnpm install

# 2. Run all frontend applications concurrently
pnpm dev

# 3. Or run specific apps
pnpm --filter @ec/web dev    # Port 3000
pnpm --filter @ec/admin dev  # Port 3001
```

### Option 3: Kubernetes (Kustomize / Minikube)

Deploy the system to a local Minikube cluster using our hardened Kustomize overlays:

```bash
# 1. Build local container images
./scripts/k8s-build-images.sh  # or .\scripts\k8s-build-images.ps1 on Windows

# 2. Deploy base resources and local overlay
./scripts/k8s-deploy.sh  # or .\scripts\k8s-deploy.ps1 on Windows

# 3. Monitor rollout status
kubectl get pods -n ecommerce-microservices -w

# 4. Seed demo data & verify catalog
./scripts/bootstrap-demo.sh --target k8s  # or .\scripts\bootstrap-demo.ps1 -Target k8s on Windows
```

Kubernetes access points:
- **Web Storefront:** [http://localhost:30000](http://localhost:30000)
- **Admin Dispatch Portal:** [http://localhost:30001](http://localhost:30001)
- **API Gateway Entrypoint:** [http://localhost:30080/api/v1/](http://localhost:30080/api/v1/)

---

## 🧩 Backend Microservices

Each service operates independently with its own isolated database schema, settings, and migration history:

| Service | Public API Base | Port | Database | Primary Responsibility |
| :--- | :--- | :---: | :--- | :--- |
| **[user-service](file:///D:/Sv23/EC/backend/services/user-service/README.md)** | `/api/v1/auth/`, `/users/` | `8001` | `user_db` | User identity, Google OAuth (code/token verification), JWT auth, addresses, active status enforcement |
| **[product-service](file:///D:/Sv23/EC/backend/services/product-service/README.md)** | `/api/v1/catalog/`, `/inventory/` | `8002` | `product_db` | Product catalog, categories, variants, row-locked stock reservations (`select_for_update`), server pricing |
| **[order-service](file:///D:/Sv23/EC/backend/services/order-service/README.md)** | `/api/v1/orders/`, `/cart/` | `8003` | `order_db` | Cart state, server price enforcement, order checkout, stock confirmation, delivery tracking & rider tokens |
| **[payment-service](file:///D:/Sv23/EC/backend/services/payment-service/README.md)** | `/api/v1/payments/` | `8004` | `payment_db` | NBC Bakong KHQR EMVCo dynamic payloads, MD5 hash verification, fail-closed sandbox guard, payment audit |
| **[notification-service](file:///D:/Sv23/EC/backend/services/notification-service/README.md)** | `/api/v1/notifications/` | `8005` | `notification_db` | Caller-scoped notification records, Telegram bot dispatch, transactional SMTP email notifications |

For more details on inter-service contracts and architecture, refer to the [Backend Services Overview](file:///D:/Sv23/EC/backend/services/README.md).

---

## 🧪 Testing & Quality Assurance

We enforce strict test coverage and static analysis across all workspaces:

```bash
# Run all frontend tests across packages and apps (Vitest)
pnpm test

# Run frontend TypeScript type checking
pnpm typecheck

# Run frontend ESLint checks
pnpm lint

# Run all Python & backend microservice pytest suites (py-common + all 5 services)
python scripts/run_all_tests.py

# Check for database migration drift
TESTING=True python -B backend/services/user-service/manage.py makemigrations --check --dry-run

# Backup & restore PostgreSQL databases
./scripts/backup-postgres.sh --target compose   # outputs backups/clothes-ec-*.sql.gz
./scripts/restore-postgres.sh backups/<archive>.sql.gz --target compose
```

### Architecture Decision Summary (ADR-001) & Defense Checklist
- **Shared Contracts & Isolation:** All TypeScript contracts live in `packages/types`; shared Python JWT/HMAC/KHQR helpers live in `packages/py-common`; PostgreSQL runs 5 isolated databases with `REVOKE CONNECT ... FROM PUBLIC` and `NetworkPolicy` ingress isolation (`ecommerce-microservices` namespace).
- **Distributed Saga & Reliability:** Stock reservations (`select_for_update`), Bakong KHQR expiration/refresh extension, transactional `OrderOutboxEvent` delivery with exponential backoff, and idempotent internal refund endpoints keep cross-service state consistent.
- **Defense Verification Gate:** `pnpm typecheck`, `pnpm lint`, `pnpm test`, `pnpm build`, `python scripts/run_all_tests.py`, 5-service `makemigrations --check --dry-run`, `docker compose --profile all config --quiet`, and `kubectl kustomize infrastructure/kubernetes/overlays/local`.

### Continuous Integration Pipeline
Every pull request triggers automated GitHub Actions workflows:
1. **Frontend CI Pipeline (`.github/workflows/frontend-ci.yml`)**: Typecheck, lint, and Vitest test suite via Turborepo caching.
2. **Backend Microservices Test Suite (`.github/workflows/backend-tests.yml`)**: Pytest runs across all 5 microservices and the legacy backend, with automated migration drift checks.
3. **Security & Quality Scans (`.github/workflows/security-scan.yml`)**: Secret scanning with Gitleaks, Python dependency audit with `pip-audit`, and AST linting with Ruff.

---

## 🔒 Security & Guardrails

- **Constant-Time Verification**: All token comparisons (delivery tokens, guest order tokens, inter-service API keys) use `hmac.compare_digest` to prevent timing attacks.
- **Fail-Closed Auth & Verification**: Missing credentials, unverified emails, inactive accounts, and disabled demo toggles immediately fail closed with explicit HTTP 401/403/400 errors.
- **Row-Locked Inventory**: Product stock reservations execute inside atomic transactions with database row-level locking (`select_for_update`), eliminating overselling during high-concurrency flash sales.
- **Authoritative Server Pricing**: Client-submitted order totals are discarded; prices, line items, and shipping costs are calculated authoritatively on the backend.
- **Container Hardening**: All Docker images execute under dedicated, unprivileged non-root users (`app`) with explicit resource limits and health probes in Kubernetes.

---

## 📚 Documentation Index

- **Applications**:
  - [Web Storefront Guide](file:///D:/Sv23/EC/apps/web/README.md)
  - [Admin Dispatch Portal Guide](file:///D:/Sv23/EC/apps/admin/README.md)
- **Microservices**:
  - [User Service](file:///D:/Sv23/EC/backend/services/user-service/README.md)
  - [Product Service](file:///D:/Sv23/EC/backend/services/product-service/README.md)
  - [Order Service](file:///D:/Sv23/EC/backend/services/order-service/README.md)
  - [Payment Service](file:///D:/Sv23/EC/backend/services/payment-service/README.md)
  - [Notification Service](file:///D:/Sv23/EC/backend/services/notification-service/README.md)
- **Packages & Shared Libraries**:
  - [Map Basemap Package (`@ec/map-basemap`)](file:///D:/Sv23/EC/packages/map-basemap/README.md)
  - [Shared Python Package (`@ec/py-common`)](file:///D:/Sv23/EC/packages/py-common/README.md)
  - [Shared TypeScript Types (`@ec/types`)](file:///D:/Sv23/EC/packages/types/README.md)
  - [TypeScript Configs (`@ec/typescript-config`)](file:///D:/Sv23/EC/packages/typescript-config/README.md)
- **Infrastructure & Deployment**:
  - [Infrastructure Guide](file:///D:/Sv23/EC/infrastructure/README.md)
  - [API Gateway Nginx Guide](file:///D:/Sv23/EC/backend/api-gateway/README.md)
  - [MapLibre Migration Guide](file:///D:/Sv23/EC/docs/migrations/maplibre-migration/README.md)
  - [Changelog & Release Notes](file:///D:/Sv23/EC/CHANGELOG.md)

---

## 📄 License

This project is licensed under the [MIT License](file:///D:/Sv23/EC/LICENSE).
