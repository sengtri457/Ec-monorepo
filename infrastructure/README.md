# 🏗️ Clothes™ — Infrastructure & Deployment

<div align="center">

[![Docker](https://img.shields.io/badge/Docker-Compose_v2-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Kustomize-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white)](https://kubernetes.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16_Alpine-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Nginx](https://img.shields.io/badge/Nginx-API_Gateway-009639?style=for-the-badge&logo=nginx&logoColor=white)](https://nginx.org/)

<p align="center">
  <strong>"Production-Grade Cloud-Native Deployment"</strong><br />
  Infrastructure manifests, container definitions, database provisioning, and Kubernetes orchestration.
</p>

</div>

---

## 📖 Overview

The `infrastructure/` directory contains all container orchestration, deployment manifests, and database initialization logic for the Clothes™ e-commerce platform. The system supports two primary runtime environments:

1. **Docker Compose (`infrastructure/docker/`)**: For rapid local development and testing, supporting dual profiles (`core` and `all`).
2. **Kubernetes with Kustomize (`infrastructure/kubernetes/`)**: For production-like orchestration, featuring declarative overlays, multi-tenant database provisioning, zero-downtime rolling updates, and health probes.

---

## 📂 Directory Layout

```text
infrastructure/
├── docker/
│   ├── docker-compose.yml             # Dual-profile Docker Compose environment
│   ├── .env.example                   # Baseline environment variables template
│   └── .env                           # Local environment configuration
├── kubernetes/
│   ├── base/                          # Declarative base K8s resources (namespace: ec-store)
│   │   ├── configmaps/                # Gateway Nginx, Postgres init & microservice configs
│   │   ├── cronjobs/                  # Reaping cronjob for expired stock reservations
│   │   ├── deployments/               # App, gateway & microservice deployment specs
│   │   ├── secrets/                   # Base secrets for JWT, DB passwords, API keys
│   │   ├── services/                  # ClusterIP service definitions
│   │   ├── storage/                   # PersistentVolumeClaim for PostgreSQL
│   │   ├── namespace.yaml             # Dedicated ec-store namespace
│   │   └── kustomization.yaml         # Kustomize base manifest
│   └── overlays/
│       └── local/                     # Minikube / local development overlay
│           ├── patches/               # NodePort service patches (Web: 30000, Admin: 30001, Gateway: 30080)
│           └── kustomization.yaml     # Local overlay configuration
└── postgres/
    └── init/
        └── 01-init-databases.sql      # Multi-tenant SQL script provisioning 5 distinct DBs
```

---

## 🐳 Docker Compose Environment

### Dual-Profile Architecture

`infrastructure/docker/docker-compose.yml` supports two profiles:

| Profile | Command Flag | Included Services | Use Case |
| :--- | :--- | :--- | :--- |
| **`core`** | `--profile core` | PostgreSQL, 5 Django Microservices, Nginx API Gateway | Backend development with local frontends (`pnpm dev`) |
| **`all`** | `--profile all` | Everything in `core` + Next.js Web Storefront + Next.js Admin Portal | Full end-to-end containerized system |

### Usage Commands

```bash
# Start backend core services only (Ports 8000 gateway, 5432 postgres)
docker compose -f infrastructure/docker/docker-compose.yml --profile core up -d

# Start complete full-stack environment
docker compose -f infrastructure/docker/docker-compose.yml --profile all up --build -d

# Check service health status
docker compose -f infrastructure/docker/docker-compose.yml ps

# Follow logs for a specific microservice
docker compose -f infrastructure/docker/docker-compose.yml logs -f order-service

# Tear down all containers and networks
docker compose -f infrastructure/docker/docker-compose.yml down
```

---

## ☸️ Kubernetes (Kustomize) Architecture

### Key Kubernetes Features
- **InitContainers for Migrations**: Each microservice Deployment runs an `initContainer` executing `python manage.py migrate --noinput` against its respective PostgreSQL database before starting the main Gunicorn application container.
- **Automated Health Probes**: Liveness and readiness HTTP probes query `/health/` endpoints across all pods to guarantee traffic is only routed to healthy containers.
- **Security Hardening**:
  - Main containers run as non-root unprivileged `app` users (`runAsUser: 1000`).
  - Read-only root filesystem permissions where appropriate.
  - Resource requests and limits defined for CPU and memory to prevent noisy neighbor starvation.
- **Reservation Reaper CronJob**: A Kubernetes `CronJob` (`reap-expired-reservations.yaml`) runs every 5 minutes to release expired stock reservations held by abandoned checkouts.

### Deployment Instructions

#### 1. Build Local Images
```bash
# PowerShell
.\scripts\k8s-build-images.ps1

# Bash
./scripts/k8s-build-images.sh
```

#### 2. Apply Kustomize Overlay
```bash
# Apply local overlay to Minikube cluster
kubectl apply -k infrastructure/kubernetes/overlays/local

# Verify rollout status
kubectl get pods -n ec-store -w
```

#### 3. Access NodePort Endpoints
When using Minikube or local cluster with NodePorts:
- **Web Storefront:** `http://<minikube-ip>:30000`
- **Admin Portal:** `http://<minikube-ip>:30001`
- **API Gateway:** `http://<minikube-ip>:30080/api/v1/`
- **PostgreSQL Database:** `localhost:30432`

---

## 🗄️ Multi-Tenant PostgreSQL Provisioning

Microservices adhere strictly to the **Database-per-Service** pattern. During initial container initialization, `infrastructure/postgres/init/01-init-databases.sql` automatically provisions:

1. `user_db`: Isolated schema for user authentication, accounts, and addresses.
2. `product_db`: Isolated schema for product catalog, categories, and inventory.
3. `order_db`: Isolated schema for carts, orders, shipments, and rider tokens.
4. `payment_db`: Isolated schema for payment transactions and KHQR logs.
5. `notification_db`: Isolated schema for user notifications and dispatch logs.
