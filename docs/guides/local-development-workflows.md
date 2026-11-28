# Local Development & Cluster Stability Workflows

This guide outlines how to run and develop the E-Commerce microservices platform locally with 100% stability.

---

## 🚀 Quick Decision Matrix

| Workflow | Best For | Commands | Ports | Resource Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Option A: Lightweight Dev (Recommended)** | Frontend & Backend feature work, instant HMR | `.\scripts\compose-dev.ps1 up`<br/>`pnpm dev:web`<br/>`pnpm dev:admin` | Backend: `:80`<br/>Web: `:3000`<br/>Admin: `:3001` | ~500MB RAM<br/>Low CPU |
| **Option B: Full-Stack Compose** | 100% containerized integration testing | `.\scripts\compose-dev.ps1 up -All` | Backend: `:80`<br/>Web: `:3000`<br/>Admin: `:3001` | ~1.2GB RAM |
| **Option C: Hardened Kubernetes** | University presentation & K8s cluster demo | `.\scripts\k8s-deploy.ps1` | Gateway: `:30080`<br/>Web: `:30000`<br/>Admin: `:30001` | ~1.5GB RAM |

---

## 🛠️ Option A: Lightweight Dev (Docker Compose + Native Dev)

Runs PostgreSQL, the 5 Django microservices, and Nginx Gateway in Docker containers with mounted source volumes (`/app`), while running Next.js frontends on your host for instant Hot Module Replacement (HMR).

### 1. Start Backend Stack
```powershell
# PowerShell
.\scripts\compose-dev.ps1 up

# Bash (Linux/macOS)
./scripts/compose-dev.sh up
```

### 2. Start Frontends with Turborepo
```powershell
pnpm dev:web     # Starts Customer Storefront on http://localhost:3000
pnpm dev:admin   # Starts Admin Portal on http://localhost:3001
```

### 3. Teardown
```powershell
.\scripts\compose-dev.ps1 down
```

---

## 📦 Option B: Full-Stack Docker Compose (`--profile all`)

Runs all 9 services inside Docker containers, including the standalone Next.js builds.

```powershell
# Start all 9 services
.\scripts\compose-dev.ps1 up -All

# Check container health status
.\scripts\compose-dev.ps1 ps

# Follow logs
.\scripts\compose-dev.ps1 logs -Service product-service

# Stop all containers
.\scripts\compose-dev.ps1 down
```

---

## ☸️ Option C: Hardened Kubernetes (Docker Desktop)

All Kubernetes deployment manifests have been hardened to eliminate cascading probe timeouts:
- **Direct `pg_isready` Execution**: Eliminates the shell `/bin/sh -c` fork overhead in PostgreSQL health checks.
- **Extended Timeouts**: Probe timeouts increased from `3s` to `10s` and `failureThreshold` set to `5`.
- **`Recreate` Strategy**: All deployments use `strategy.type: Recreate` so single-node Docker Desktop never runs out of memory (`Insufficient memory`) attempting duplicate rolling updates.
- **Right-Sized Memory Requests**: Base memory requests set to `64Mi` per service with burstable `limits` up to `384Mi` - `512Mi`.

### Deploy to Kubernetes
```powershell
kubectl apply -k infrastructure/kubernetes/overlays/local
```

### Check Cluster Status
```powershell
kubectl get pods -n ecommerce-microservices
```

### Live Access Endpoints
- **Customer Storefront**: `http://localhost:30000`
- **Admin Dashboard**: `http://localhost:30001`
- **Nginx API Gateway**: `http://localhost:30080/health`
- **Product Catalog API**: `http://localhost:30080/api/v1/catalog/products/`
